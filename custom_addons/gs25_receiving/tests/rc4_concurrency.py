"""Odoo shell races on the authorized test database. Commits only isolated fixtures."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from unittest import TestCase
from uuid import uuid4

from odoo import Command, api, fields
from odoo.exceptions import ValidationError
from odoo.service.model import retrying

from odoo.addons.gs25_receiving.tests.test_receiving_resolution import TestReceivingResolution


def run(env):
    if env.cr.dbname != "gs25_mis_test_replenishment":
        raise RuntimeError("Use gs25_mis_test_replenishment for RC-4 concurrency.")
    tag = "RC4-RACE-" + uuid4().hex[:8]
    company = env["res.company"].create({"name": tag, "gs25_auto_check": False})
    context = {"allowed_company_ids": [company.id], "no_reset_password": True, "tracking_disable": True}
    db = env(context=context)
    fixture = TestCase()
    fixture.env, fixture.company = db, company
    fixture.dw, fixture.nvt = db["stock.warehouse"].create([
        {"name": tag + " " + code, "code": code, "company_id": company.id} for code in ("DW", "NVT")
    ])
    fixture.nvt.write({"reception_steps": "two_steps", "resupply_wh_ids": [Command.link(fixture.dw.id)]})
    company.write({"gs25_store_warehouse_id": fixture.nvt.id, "gs25_central_warehouse_id": fixture.dw.id})
    fixture.transit = db["stock.location"].create({"name": tag, "usage": "transit", "company_id": company.id})
    fixture.product = db["product.product"].create({"name": tag, "is_storable": True})
    fixture.tracked = db["product.product"].create({
        "name": tag + " lot", "is_storable": True, "tracking": "lot", "use_expiration_date": True,
    })
    lot = db["stock.lot"].create({
        "name": tag, "product_id": fixture.tracked.id, "company_id": company.id,
        "expiration_date": fields.Datetime.add(fields.Datetime.now(), days=15),
    })
    fixture.employee, fixture.manager, fixture.warehouse_user = db["res.users"].create([{
        "name": tag + role, "login": tag + role, "company_id": company.id,
        "company_ids": [Command.set(company.ids)],
        "group_ids": [Command.link(db.ref("gs25_receiving.group_receiving_" + role).id)],
    } for role in ("user", "manager", "warehouse")])
    for name in ("_proposal", "_chain", "_start", "_count", "_qc_values", "_layout", "_prepared", "_exceptions",
                 "_isolate", "_configure", "_forward", "_quoted", "_step", "_propose", "_agree", "_dw_hold"):
        setattr(fixture, name, getattr(TestReceivingResolution, name).__get__(fixture))
    cfg = fixture._layout()
    fixture.manager.group_ids = [Command.link(db.ref("stock.group_stock_user").id)]
    fixture._configure(dw_return_location_id=fixture._dw_hold().id, allow_makeup=True,
                       scrap_approver_ids=[Command.link(fixture.manager.id)],
                       scrap_executor_ids=[Command.link(fixture.manager.id)],
                       release_approver_ids=[Command.link(fixture.manager.id)],
                       release_executor_ids=[Command.link(fixture.manager.id)])

    def held_case(tracked=False):
        _, receipt, _ = fixture._prepared(2, 2, 0, 2, fixture.tracked if tracked else None, lot if tracked else None,
                                          "match" if tracked else "na")
        fixture._isolate(receipt, 2)
        receipt.action_gs25_finalize_receipt()
        return fixture._forward(receipt)

    reply, review, returning, closing, disposal, releasing = [
        held_case(tracked) for tracked in (False, False, False, False, True, True)
    ]
    emp, manager, dw = fixture.employee.id, fixture.manager.id, fixture.warehouse_user.id
    for case in (reply, review):
        fixture._step(case, fixture.warehouse_user, "accept_dw")
        fixture._propose(case, "return", 2)
    fixture._step(review, fixture.warehouse_user, "respond")
    return_plan = fixture._agree(returning, "return", 2).id
    closing_plan = fixture._agree(closing, "return", 2).id
    fixture._step(closing, fixture.employee, "start", plan_id=closing_plan)
    scrap_plan = fixture._agree(disposal, "scrap", 2).id
    release_plan = fixture._agree(releasing, "release", 2).id
    fixture._step(releasing, fixture.manager, "reinspect", plan_id=release_plan,
                  ownership_verified=True, inspection_result="pass", evidence=True)
    fixture._step(releasing, fixture.manager, "start", plan_id=release_plan)
    # Only the remaining shared lot quantity can be consumed by the racing documents.
    db["stock.quant"]._update_available_quantity(fixture.tracked, cfg.rejected_id, -2, lot_id=lot)
    _, excess, _ = fixture._prepared(30, 35, 33, 2)
    fixture._isolate(excess, 2, overlap=2)
    excess.action_gs25_finalize_receipt()
    sl, kd = fixture._forward(excess, "sl"), fixture._forward(excess, "kd")
    for case in (sl, kd):
        fixture._step(case, fixture.warehouse_user, "accept_dw")
    _, short, _ = fixture._prepared(10, 8, 8, 0)
    short.action_gs25_finalize_receipt()
    short.action_gs25_store_accepted()
    makeup = fixture._forward(short, "sl")
    fixture._step(makeup, fixture.warehouse_user, "accept_dw")
    makeup_plan = fixture._propose(makeup, "makeup", 2, "in_transit").id
    fixture._step(makeup, fixture.warehouse_user, "respond")
    fixture._step(makeup, fixture.manager, "agree")
    registry, admin_uid = env.registry, env.uid
    env.cr.commit()

    def compete(label, first, second, winner, contender, verify, lock=None):
        first_case, first_actor, first_role = first
        second_case, second_actor = second
        signal = Event()
        shared = {}

        def compete_loser():
            with registry.cursor() as cr:
                actor = api.Environment(cr, second_actor, context)
                case = actor["gs25.receiving.exception"].browse(second_case.id)
                cr.execute("SELECT pg_backend_pid()")
                shared["pid"] = cr.fetchone()[0]
                version = case.resolution_version
                attempts = 0

                def operation():
                    nonlocal attempts
                    attempts += 1
                    signal.set()
                    contender(case, version)

                try:
                    retrying(operation, actor)
                except ValidationError as error:
                    cr.rollback()
                    return attempts, str(error)
                raise AssertionError(label + ": competing operation succeeded")

        with ThreadPoolExecutor(max_workers=1) as pool:
            with registry.cursor() as cr:
                actor = api.Environment(cr, first_actor, context)
                case = actor["gs25.receiving.exception"].browse(first_case.id)
                version = case.resolution_version
                case._gs25_rc4_lock(first_role, version)
                if lock:
                    lock(case)
                future = pool.submit(compete_loser)
                assert signal.wait(10), label
                with registry.cursor() as observer:
                    until = monotonic() + 12
                    while monotonic() < until:
                        observer.execute("SELECT cardinality(pg_blocking_pids(%s))", (shared["pid"],))
                        if observer.fetchone()[0]:
                            break
                        if future.done():
                            raise AssertionError((label, future.result()))
                        sleep(0.03)
                    else:
                        raise AssertionError(label + ": PostgreSQL lock wait not observed")
                retrying(lambda: winner(case, version), actor)
            attempts, error = future.result(35)
        assert attempts >= 2, (label, attempts, error)
        with registry.cursor() as cr:
            checks = api.Environment(cr, admin_uid, context)
            verify(checks["gs25.receiving.exception"].browse(first_case.id))
        print("RC4_RACE PASS", label, "retries", attempts - 1, error, flush=True)

    def stage(operation):
        return lambda case, version: case._gs25_rc4_transition(operation, version, "RC4 fixture")

    def execute(plan_id, operation):
        return lambda case, version: getattr(case.env["gs25.receiving.exception.plan"].browse(plan_id), operation)(
            version, "RC4 fixture",
        )

    def check_reply(case):
        assert case.state == "answered"
        assert len(case.resolution_event_ids.filtered(lambda e: e.operation == "respond")) == 1

    def check_review(case):
        assert case.state == "verifying" and case.response_version == 2
        assert case.line_ids.plan_ids.state == "superseded"

    def check_return(case):
        plan = case.line_ids.plan_ids
        assert plan.state == "executing" and not plan.executed_qty and plan.execution_picking_id.state == "draft"

    def check_close(case):
        assert case.state == "handling" and case.line_ids.plan_ids.executed_qty == 2 and case._gs25_rc4_complete()

    def hold_quantity(case):
        plan = case.env["gs25.receiving.exception.plan"].browse(scrap_plan)
        picking, qc, location = plan._gs25_posted_source(case)
        picking._gs25_check_available_stock({0: [(qc, 2)]}, location, reservations=True)

    def start_with_evidence(plan_id):
        def start(case, version):
            wizard = case.env["gs25.receiving.resolution.wizard"].create({
                "case_id": case.id, "operation": "start", "version": version, "plan_id": plan_id,
                "note": "RC4 race fixture",
            })
            evidence = case.env["ir.attachment"].create({
                "name": "RC4 race fixture.txt", "raw": b"RC4 fixture", "res_model": wizard._name, "res_id": wizard.id,
            })
            wizard.evidence_ids = [Command.link(evidence.id)]
            wizard.action_confirm()
        return start

    def check_scrap(case):
        plan = case.env["gs25.receiving.exception.plan"].browse(scrap_plan)
        replacement = case.env["gs25.receiving.exception.plan"].browse(release_plan)
        assert plan.execution_scrap_id.state == "done" and plan.executed_qty == 2
        assert replacement.execution_picking_id.state == "draft" and not replacement.executed_qty

    def propose_hold(quantity):
        return lambda case, version: case.env["gs25.receiving.exception.plan"]._gs25_rc4_add(
            case.line_ids, "hold", quantity, "RC4 overlap race fixture", "custody", version,
        )

    def check_overlap(case):
        assert case.line_ids.plan_ids.quantity == 2
        same_receipt_sl = case.picking_id.gs25_exception_ids.filtered(lambda item: item.kind == "sl")
        assert not same_receipt_sl.line_ids.plan_ids and same_receipt_sl.line_ids._gs25_rc4_capacity() == 3

    def check_makeup(case):
        plan = case.line_ids.plan_ids
        docs = case.env["stock.picking"].search([("gs25_resolution_plan_id", "=", plan.id)])
        assert len(docs) == 2 and set(docs.mapped("gs25_resolution_kind")) == {"makeup_out", "makeup_in"}
        assert plan.state == "executing" and not plan.executed_qty

    compete("RESPOND", (reply, dw, "warehouse"), (reply, dw), stage("respond"), stage("respond"), check_reply)
    compete("AGREE_REVIEW", (review, manager, "manager"), (review, manager), stage("review"), stage("agree"), check_review)
    compete("RETURN_TWICE", (returning, emp, "user"), (returning, emp), execute(return_plan, "_gs25_rc4_start"),
            execute(return_plan, "_gs25_rc4_start"), check_return)
    compete("CLOSE_PROGRESS", (closing, manager, "manager"), (closing, manager), execute(closing_plan, "_gs25_rc4_finish"),
            stage("close"), check_close)
    compete("SCRAP_RELEASE", (disposal, manager, "user"), (releasing, manager), start_with_evidence(scrap_plan),
            execute(release_plan, "_gs25_rc4_finish"), check_scrap, lock=hold_quantity)
    compete("OVERLAP", (kd, dw, "warehouse"), (sl, dw), propose_hold(2), propose_hold(5), check_overlap)
    compete("MAKEUP_TWICE", (makeup, dw, "warehouse"), (makeup, dw), start_with_evidence(makeup_plan),
            start_with_evidence(makeup_plan), check_makeup)
    print("RC4_RACE COMPLETE", tag, flush=True)


if "env" in globals():
    run(env)
