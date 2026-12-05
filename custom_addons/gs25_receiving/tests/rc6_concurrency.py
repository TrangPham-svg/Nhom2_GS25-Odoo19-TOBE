"""Run the RC-6 reminder races and manual Cron triggers in the test database."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from odoo import Command, api, fields
from odoo.service.model import retrying

from odoo.addons.gs25_receiving.tests.test_receiving_reporting import TestReceivingReporting


def run(env):
    if env.cr.dbname != "gs25_mis_test_replenishment":
        raise RuntimeError("Use gs25_mis_test_replenishment for RC-6 concurrency.")
    tag = "RC6-RACE-" + uuid4().hex[:8]
    company = env["res.company"].create({"name": tag, "gs25_auto_check": False})
    context = {"allowed_company_ids": company.ids, "no_reset_password": True, "tracking_disable": True}
    db = env(context=context)
    fixture = TestCase()
    fixture.env, fixture.company = db, company
    fixture.dw, fixture.nvt = db["stock.warehouse"].create([{
        "name": tag + " " + code, "code": code, "company_id": company.id,
    } for code in ("DW", "NVT")])
    fixture.nvt.write({"reception_steps": "two_steps", "resupply_wh_ids": [Command.link(fixture.dw.id)]})
    company.write({"gs25_store_warehouse_id": fixture.nvt.id, "gs25_central_warehouse_id": fixture.dw.id})
    fixture.transit = db["stock.location"].create({"name": tag, "usage": "transit", "company_id": company.id})
    fixture.product = db["product.product"].create({"name": tag, "is_storable": True})
    fixture.employee, fixture.manager, fixture.warehouse_user = db["res.users"].create([{
        "name": tag + role, "login": tag + role, "company_id": company.id, "company_ids": [Command.set(company.ids)],
        "group_ids": [Command.link(db.ref("gs25_receiving.group_receiving_" + role).id)],
    } for role in ("user", "manager", "warehouse")])
    for name in ("_proposal", "_chain", "_start", "_count", "_qc_values", "_layout", "_prepared", "_exceptions",
                 "_isolate", "_policy", "_forward_shortage", "_shelf_layout", "_shelf_rule", "_put", "_quant"):
        setattr(fixture, name, getattr(TestReceivingReporting, name).__get__(fixture))
    fixture._policy(response_minutes=60, resolution_minutes=120, quarantine_reminder_minutes=10)
    cfg = fixture._layout()
    _, short_receipt, _ = fixture._prepared(10, 8, 8, 0)
    case = fixture._forward_shortage(short_receipt)
    _, receipt, _ = fixture._prepared(5, 5, 0, 5)
    fixture._isolate(receipt, 5)
    receipt.action_gs25_finalize_receipt()
    line = fixture._exceptions(receipt.sudo(), "kd").line_ids
    now = fields.Datetime.now()
    line.isolation_picking_id._gs25_write_receipt({"date_done": fields.Datetime.subtract(now, minutes=11)})
    case._gs25_update({"response_due_at": fields.Datetime.subtract(now, minutes=1)})
    layout = fixture._shelf_layout()
    rule = fixture._shelf_rule(layout)
    fixture._put(layout.storage_id, 7)

    cases = (
        ("sla", f"sla:{case.id}:response", "GS25 - Quá hạn phản hồi kho tổng", case.name, fixture.warehouse_user.partner_id.id),
        ("quarantine", f"quarantine:{company.id}:{cfg.rejected_id.id}:{fixture.product.id}:0",
         "GS25 - Tồn cách ly cần xử lý", line.exception_id.display_name, fixture.manager.partner_id.id),
        ("shelf", f"shelf:{rule.id}", "GS25 - Kệ cần bổ sung", tag, fixture.manager.partner_id.id),
    )
    stock_domain = [("company_id", "=", company.id)]
    fixture_company_id = company.id
    registry, admin = env.registry, env.uid

    def stock_snapshot(actor):
        picks = actor["stock.picking"].search(stock_domain, order="id")
        quants = actor["stock.quant"].search(stock_domain, order="id")
        return ([(p.id, p.state) for p in picks], [(q.id, q.quantity, q.reserved_quantity) for q in quants])

    before = stock_snapshot(db)
    env.cr.commit()

    def action(actor, name):
        cron = actor.ref("gs25_receiving.cron_receiving_" + name)
        assert not cron.active
        cron.ir_actions_server_id.run()

    def check(actor, key, subject, body, partner_id):
        messages = actor["mail.message"].search([("subject", "=", subject), ("body", "ilike", body)])
        assert len(messages) == 1, (key, messages)
        assert messages.partner_ids.ids == [partner_id], (key, messages.partner_ids.ids)
        actor.cr.execute("SELECT count(*) FROM gs25_receiving_reminder WHERE key = %s", (key,))
        assert actor.cr.fetchone()[0] == 1, key
        assert stock_snapshot(actor) == before, key

    def race(name, key, subject, body, partner_id):
        ready = Event()
        state = {}

        def second():
            with registry.cursor() as cr:
                actor = api.Environment(cr, admin, context)
                cr.execute("SELECT pg_backend_pid()")
                state["pid"] = cr.fetchone()[0]
                attempts = 0

                def operation():
                    nonlocal attempts
                    attempts += 1
                    ready.set()
                    action(actor, name)

                retrying(operation, actor)
                return attempts

        with ThreadPoolExecutor(max_workers=1) as pool:
            with registry.cursor() as cr:
                actor = api.Environment(cr, admin, context)
                action(actor, name)
                future = pool.submit(second)
                assert ready.wait(10), name
                with registry.cursor() as observer:
                    until = monotonic() + 12
                    while monotonic() < until:
                        observer.execute("SELECT cardinality(pg_blocking_pids(%s))", (state["pid"],))
                        if observer.fetchone()[0]:
                            break
                        if future.done():
                            raise AssertionError((name, "no lock wait", future.result()))
                        sleep(0.03)
                    else:
                        raise AssertionError(name + ": PostgreSQL wait not observed")
                cr.commit()
            attempts = future.result(45)
        with registry.cursor() as cr:
            check(api.Environment(cr, admin, context), key, subject, body, partner_id)
        print("RC6_RACE PASS", name, "attempts", attempts, "one notification, stock unchanged", flush=True)

    for details in cases:
        race(*details)

    # Run the actual Odoo scheduler action in its own cursor, restricted to this fixture company.
    model = type(db["gs25.receiving.reminder"])
    for name, key, subject, body, partner_id in cases:
        method = "_cron_gs25_" + name
        original = getattr(model, method)

        @api.model
        def scoped(record):
            return original(record.with_context(allowed_company_ids=[fixture_company_id]))

        with patch.object(model, method, scoped), registry.cursor() as cr:
            actor = api.Environment(cr, admin, context)
            cron = actor.ref("gs25_receiving.cron_receiving_" + name)
            assert cron.method_direct_trigger() is True, name
            assert not cron.active, name
            cr.commit()
        with registry.cursor() as cr:
            check(api.Environment(cr, admin, context), key, subject, body, partner_id)
        print("RC6_CRON PASS", name, "manual trigger succeeds and stays inactive", flush=True)


run(env)
