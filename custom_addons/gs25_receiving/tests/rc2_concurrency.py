"""Run via Odoo shell on the dedicated test database. Commits isolated fixture records."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

from odoo import Command, api
from odoo.exceptions import ValidationError
from odoo.service.model import retrying


def run(env):
    if env.cr.dbname != "gs25_mis_test_replenishment":
        raise RuntimeError("RC-2 concurrency requires gs25_mis_test_replenishment.")
    tag = "RC2-RACE-" + uuid4().hex[:8]
    company = env["res.company"].create({"name": tag, "gs25_auto_check": False})
    ctx = {"allowed_company_ids": [company.id], "no_reset_password": True, "tracking_disable": True}
    db = env(context=ctx)
    dw, nvt = db["stock.warehouse"].create([
        {"name": tag + " DW", "code": "DW", "company_id": company.id},
        {"name": tag + " NVT", "code": "NVT", "company_id": company.id},
    ])
    nvt.write({"reception_steps": "two_steps", "resupply_wh_ids": [Command.link(dw.id)]})
    company.write({"gs25_store_warehouse_id": nvt.id, "gs25_central_warehouse_id": dw.id})
    transit = db["stock.location"].create({"name": tag, "usage": "transit", "company_id": company.id})
    employee, manager = db["res.users"].create([{
        "name": tag + role, "login": tag + role, "company_id": company.id,
        "company_ids": [Command.set(company.ids)],
        "group_ids": [Command.link(db.ref("gs25_receiving.group_receiving_" + role).id)],
    } for role in ("user", "manager")]).ids
    sequences = db["ir.sequence"].create([{
        "name": tag + kind, "code": "gs25.receiving." + kind, "prefix": tag + "-" + kind + "-",
        "company_id": company.id, "implementation": "standard",
    } for kind in ("sl", "kd")])
    registry, admin_uid = env.registry, env.uid

    def setup(label):
        product = db["product.product"].create({"name": tag + label, "is_storable": True})
        proposal = db["gs25.replenishment.proposal"].with_context(gs25_proposal_internal=True).create({
            "warehouse_id": nvt.id,
            "line_ids": [Command.create({"product_id": product.id, "approved_qty": 10, "suggested_qty": 10})],
        })
        proposal._gs25_write_internal({"name": tag + label, "state": "ordered"})

        def transfer(picking_type, source, destination, origin=None):
            picking = db["stock.picking"].create({
                "picking_type_id": picking_type.id, "location_id": source.id, "location_dest_id": destination.id,
                "gs25_proposal_id": proposal.id,
            })
            move = db["stock.move"].create({
                "picking_id": picking.id, "product_id": product.id, "product_uom_qty": 10,
                "location_id": source.id, "location_dest_id": destination.id,
                "gs25_proposal_id": proposal.id, "gs25_proposal_line_id": proposal.line_ids.id,
                "move_orig_ids": [Command.link(origin.id)] if origin else [],
            })
            picking.action_confirm()
            return picking, move

        db["stock.quant"]._update_available_quantity(product, dw.lot_stock_id, 10)
        dispatch, move = transfer(dw.out_type_id, dw.lot_stock_id, transit)
        receipt, _ = transfer(nvt.in_type_id, transit, nvt.wh_input_stock_loc_id, move)
        dispatch.action_assign()
        move.picked = True
        dispatch.with_context(skip_sms=True, skip_backorder=True).button_validate()
        assert dispatch.state == "done"
        receipt = receipt.with_user(employee)
        receipt._gs25_start_receiving("RC2 fixture", None, db["ir.attachment"])
        receipt._gs25_current_count().write({"counted_qty": 5, "is_counted": True})
        return receipt

    def prepare_quality(receipt):
        receipt.action_gs25_prepare_quality()
        receipt._gs25_current_quality().write({
            "accepted_qty": 3, "rejected_qty": 2, "lot_check": "na",
            "packaging": "ok", "seal": "na", "condition": "ok", "storage": "na",
            "reason_ids": [Command.link(db.ref("gs25_receiving.quality_reason_condition").id)],
        })

    receipts = {label: setup(label) for label in ("COUNT", "QC", "SUBMIT", "RECOUNT", "RECHECK", "PLAN", "CANCEL")}
    for label, receipt in receipts.items():
        if label == "COUNT":
            continue
        receipt.action_gs25_confirm_count()
        sl = receipt.gs25_exception_ids.filtered(lambda case: case.kind == "sl")
        sl.line_ids.write({"reason": "RC2 fixture"})
        if label in ("RECOUNT", "CANCEL"):
            sl.action_submit()
        if label in ("QC", "RECHECK"):
            prepare_quality(receipt)
        if label == "RECHECK":
            receipt.action_gs25_confirm_quality()
    receipt_ids = {label: receipt.id for label, receipt in receipts.items()}
    sequence_ids = sequences.ids
    env.cr.commit()

    def acquire_race(label, winner_role, loser_role, winner, contender, verify):
        ready = Event()
        session = {}
        receipt_id = receipt_ids[label]

        def loser():
            with registry.cursor() as cr:
                actor = api.Environment(cr, loser_role, ctx)
                receipt = actor["stock.picking"].browse(receipt_id)
                cr.execute("SELECT pg_backend_pid()")
                session["pid"] = cr.fetchone()[0]
                attempts = 0

                def action():
                    nonlocal attempts
                    attempts += 1
                    ready.set()
                    contender(receipt)

                try:
                    retrying(action, actor)
                except ValidationError:
                    cr.rollback()
                    return attempts
                raise AssertionError(label + ": the competing operation unexpectedly succeeded")

        with ThreadPoolExecutor(max_workers=1) as pool:
            with registry.cursor() as cr:
                actor = api.Environment(cr, winner_role, ctx)
                receipt = actor["stock.picking"].browse(receipt_id)
                receipt._gs25_lock_receiving()
                future = pool.submit(loser)
                assert ready.wait(10), label
                with registry.cursor() as observe:
                    until = monotonic() + 10
                    while monotonic() < until:
                        observe.execute("SELECT cardinality(pg_blocking_pids(%s))", (session["pid"],))
                        if observe.fetchone()[0]:
                            break
                        sleep(0.03)
                    else:
                        raise AssertionError(label + ": no PostgreSQL lock wait")
                retrying(lambda: winner(receipt), actor)
            attempts = future.result(30)
        with registry.cursor() as cr:
            checker = api.Environment(cr, admin_uid, ctx)
            verify(checker["stock.picking"].browse(receipt_id))
        assert attempts >= 2, (label, attempts)
        print("RC2_RACE PASS", label, "retries", attempts - 1, flush=True)

    def sl(receipt):
        return receipt.gs25_exception_ids.filtered(lambda case: case.kind == "sl")

    def kd(receipt):
        return receipt.gs25_exception_ids.filtered(lambda case: case.kind == "kd")

    def verify_count(receipt):
        assert len(sl(receipt)) == 1 and sl(receipt).line_ids.quantity == 5

    def verify_quality(receipt):
        assert len(kd(receipt)) == 1 and kd(receipt).line_ids.quantity == 2

    def verify_submit(receipt):
        case = sl(receipt)
        assert case.state == "submitted" and len(case.submission_history) == 1 and case.name
        notifications = receipt.env["mail.message"].search_count([
            ("model", "=", case._name), ("res_id", "=", case.id), ("message_type", "=", "user_notification"),
        ])
        assert notifications == 1 and receipt.env["ir.sequence"].browse(sequence_ids[0]).number_next_actual == 4

    def verify_recount(receipt):
        assert sl(receipt).stale and sl(receipt).state == "supplement"

    def verify_recheck(receipt):
        assert kd(receipt).stale and not kd(receipt).name
        assert receipt.env["ir.sequence"].browse(sequence_ids[1]).number_next_actual == 1

    def propose(receipt):
        receipt.env["gs25.receiving.exception.plan"].create({
            "line_id": sl(receipt).line_ids.id, "quantity": 3, "method": "makeup",
        })

    def verify_plan(receipt):
        line = sl(receipt).line_ids
        assert len(line.plan_ids) == 1 and line.allocated_qty == 3 and line.remaining_qty == 5

    def verify_cancel(receipt):
        assert sl(receipt).state == "confirmed" and not sl(receipt).cancelled_at

    acquire_race("COUNT", employee, employee, lambda r: r.action_gs25_confirm_count(),
                 lambda r: r.action_gs25_confirm_count(), verify_count)
    acquire_race("QC", employee, employee, lambda r: r.action_gs25_confirm_quality(),
                 lambda r: r.action_gs25_confirm_quality(), verify_quality)
    acquire_race("SUBMIT", employee, employee, lambda r: sl(r).action_submit(),
                 lambda r: sl(r).action_submit(), verify_submit)
    acquire_race("RECOUNT", manager, manager, lambda r: r._gs25_reopen_receiving("recount", "RC2 fixture"),
                 lambda r: sl(r).action_confirm(), verify_recount)
    acquire_race("RECHECK", manager, employee, lambda r: r._gs25_reopen_receiving("quality", "RC2 fixture"),
                 lambda r: kd(r).action_submit(), verify_recheck)
    acquire_race("PLAN", manager, manager, propose, propose, verify_plan)
    acquire_race("CANCEL", manager, manager, lambda r: sl(r).action_confirm(),
                 lambda r: sl(r)._gs25_apply_reason("cancel", "RC2 fixture"), verify_cancel)
    print("RC2_RACE COMPLETE", tag, flush=True)


if "env" in globals():
    run(env)
