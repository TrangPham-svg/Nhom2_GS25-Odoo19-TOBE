"""Run with Odoo shell on the dedicated test database. Commits isolated fixtures."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from unittest import TestCase
from uuid import uuid4

from odoo import Command, api
from odoo.exceptions import ValidationError
from odoo.service.model import retrying

from odoo.addons.gs25_receiving.tests.test_receiving_stock import TestReceivingStock


def run(env):
    if env.cr.dbname != "gs25_mis_test_replenishment":
        raise RuntimeError("Use gs25_mis_test_replenishment for RC-3 races.")
    tag = "RC3-RACE-" + uuid4().hex[:8]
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
    fixture.employee, fixture.manager = db["res.users"].create([{
        "name": tag + role, "login": tag + role, "company_id": company.id,
        "company_ids": [Command.set(company.ids)],
        "group_ids": [Command.link(db.ref("gs25_receiving.group_receiving_" + role).id)],
    } for role in ("user", "manager")])
    for name in ("_proposal", "_chain", "_start", "_count", "_qc_values", "_layout", "_prepared", "_exceptions", "_isolate"):
        setattr(fixture, name, getattr(TestReceivingStock, name).__get__(fixture))
    config = fixture._layout()
    replacement = db["stock.location"].create({
        "name": tag + " vị trí dự phòng", "usage": "internal", "company_id": company.id,
        "location_id": config.root_id.id,
    })
    labels = ("FINAL_TWICE", "RECOUNT", "QC_RECHECK", "QUARANTINE_TWICE", "LAYOUT")
    ids = {}
    for label in labels:
        held = 3 if label in ("QUARANTINE_TWICE", "LAYOUT") else 0
        _, receipt, _ = fixture._prepared(10, 10, 10 - held, held)
        if held:
            fixture._isolate(receipt, held)
        ids[label] = receipt.id
    preview = db["stock.picking"].with_user(fixture.employee).browse(ids["LAYOUT"]).action_gs25_open_intake()
    registry, admin_uid = env.registry, env.uid
    config_id, new_location = config.id, replacement.id
    employee, manager = fixture.employee.id, fixture.manager.id
    original_rejected = config.rejected_id.id
    env.cr.commit()

    def compete(label, winner_id, winner, contender, verify, layout=False):
        receipt_id = ids[label]
        ready = Event()
        shared = {}

        def loser():
            with registry.cursor() as cr:
                actor = api.Environment(cr, employee, context)
                receipt = actor["stock.picking"].browse(receipt_id)
                cr.execute("SELECT pg_backend_pid()")
                shared["pid"] = cr.fetchone()[0]
                attempts = 0

                def action():
                    nonlocal attempts
                    attempts += 1
                    ready.set()
                    contender(receipt)

                try:
                    retrying(action, actor)
                except ValidationError as error:
                    cr.rollback()
                    return attempts, str(error)
                raise AssertionError(label + ": expected guarded rejection after PostgreSQL retry")

        with ThreadPoolExecutor(max_workers=1) as pool:
            with registry.cursor() as cr:
                actor = api.Environment(cr, winner_id, context)
                receipt = actor["stock.picking"].browse(receipt_id)
                if layout:
                    winner(receipt)
                else:
                    receipt._gs25_lock_receiving()
                future = pool.submit(loser)
                assert ready.wait(10), label
                with registry.cursor() as observe:
                    deadline = monotonic() + 10
                    while monotonic() < deadline:
                        observe.execute("SELECT cardinality(pg_blocking_pids(%s))", (shared["pid"],))
                        if observe.fetchone()[0]:
                            break
                        if future.done():
                            raise AssertionError((label, "contender finished before a lock wait", future.result()))
                        sleep(0.03)
                    else:
                        raise AssertionError(label + ": no PostgreSQL lock wait")
                retrying(lambda: None if layout else winner(receipt), actor)
            attempts, error = future.result(30)
        with registry.cursor() as cr:
            checker = api.Environment(cr, admin_uid, context)
            verify(checker["stock.picking"].browse(receipt_id))
        assert attempts >= 2, (label, attempts)
        print("RC3_RACE PASS", label, "retries", attempts - 1, error, flush=True)

    def finalize(receipt):
        receipt.action_gs25_finalize_receipt()

    def posted(receipt, quarantines):
        assert receipt.state == "done" and receipt.gs25_inventory_completed
        transfers = receipt.gs25_inventory_transfer_ids
        holds = transfers.filtered(lambda p: p.gs25_inventory_destination == "quarantine")
        assert len(holds) == quarantines and len(transfers) == quarantines + 1
        assert sum(receipt.move_line_ids.mapped("quantity")) == 10
        if holds:
            assert holds.state == "done" and sum(holds.move_line_ids.mapped("quantity")) == 3
        assert not receipt.env["stock.picking"].search_count([("backorder_id", "=", receipt.id)])

    def reopened(receipt):
        assert receipt.state != "done" and not receipt.gs25_inventory_transfer_ids
        assert receipt.gs25_quality_state == "recheck"

    def move_config(receipt):
        layout = receipt.env["gs25.receiving.quarantine.config"].browse(config_id)
        layout.rejected_id = new_location
        layout.flush_recordset()

    def stale_preview(receipt):
        receipt.env[preview["res_model"]].browse(preview["res_id"]).action_confirm()

    def unposted(receipt):
        assert receipt.state != "done" and not receipt.gs25_inventory_transfer_ids
        assert receipt.env["gs25.receiving.quarantine.config"].browse(config_id).rejected_id.id != original_rejected

    compete("FINAL_TWICE", employee, finalize, finalize, lambda receipt: posted(receipt, 0))
    compete("RECOUNT", manager, lambda r: r._gs25_reopen_receiving("recount", "RC3 fixture"),
            finalize, reopened)
    compete("QC_RECHECK", manager, lambda r: r._gs25_reopen_receiving("quality", "RC3 fixture"),
            finalize, reopened)
    compete("QUARANTINE_TWICE", employee, finalize, finalize, lambda receipt: posted(receipt, 1))
    compete("LAYOUT", manager, move_config, stale_preview, unposted, layout=True)
    print("RC3_RACE COMPLETE", tag, flush=True)


if "env" in globals():
    run(env)
