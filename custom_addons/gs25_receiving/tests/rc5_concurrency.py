"""Odoo shell tests using independent transactions and isolated committed fixtures."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from unittest import TestCase
from uuid import uuid4

from odoo import Command, api
from odoo.exceptions import ValidationError
from odoo.service.model import retrying

from odoo.addons.gs25_receiving.tests.test_receiving_shelf import ShelfFixture


def run(env):
    if env.cr.dbname != "gs25_mis_test_replenishment":
        raise RuntimeError("Use gs25_mis_test_replenishment for RC-5 concurrency.")
    tag = "RC5-RACE-" + uuid4().hex[:8]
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
    fixture.employee, fixture.manager = db["res.users"].create([{
        "name": tag + role, "login": tag + role, "company_id": company.id,
        "company_ids": [Command.set(company.ids)],
        "group_ids": [Command.link(db.ref("gs25_receiving.group_receiving_" + role).id)],
    } for role in ("user", "manager")])
    fixture.manager.group_ids = [Command.link(db.ref("stock.group_stock_user").id)]
    for name in ("_shelf_layout", "_shelf_rule", "_put", "_shelf_picking"):
        setattr(fixture, name, getattr(ShelfFixture, name).__get__(fixture))
    layout = fixture._shelf_layout()
    labels = ("CREATE", "CONFIRM", "AVAILABLE", "POS", "SCRAP", "CONFIG", "POS_CONFIRM", "SCRAP_CONFIRM")
    rules = {}
    for label in labels:
        product = db["product.product"].create({"name": tag + " " + label, "is_storable": True})
        fixture._put(layout.storage_id, 8 if label == "AVAILABLE" else 20, product=product)
        rules[label] = fixture._shelf_rule(layout, target=15 if label.endswith("_CONFIRM") else 20, product=product)
    confirm_id = fixture._shelf_picking(rules["CONFIRM"]).id
    change_id = fixture._shelf_picking(rules["CONFIG"]).id
    pos_confirm_id = fixture._shelf_picking(rules["POS_CONFIRM"]).id
    scrap_confirm_id = fixture._shelf_picking(rules["SCRAP_CONFIRM"]).id
    ids = {label: rule.id for label, rule in rules.items()}
    registry, admin = env.registry, env.uid
    employee, manager = fixture.employee.id, fixture.manager.id
    env.cr.commit()

    def compete(label, actor_id, winner, competitor, verify, stock_first=False, both_succeed=False):
        rule_id = ids[label]
        ready = Event()
        shared = {}

        def loser():
            with registry.cursor() as cr:
                actor = api.Environment(cr, employee, context)
                rule = actor["gs25.receiving.shelf.rule"].browse(rule_id)
                cr.execute("SELECT pg_backend_pid()")
                shared["pid"] = cr.fetchone()[0]
                attempts = 0

                def operation():
                    nonlocal attempts
                    attempts += 1
                    ready.set()
                    competitor(rule)

                try:
                    retrying(operation, actor)
                except ValidationError as error:
                    if both_succeed:
                        raise
                    cr.rollback()
                    return attempts, str(error)
                if both_succeed:
                    return attempts, "both committed within available quantities"
                raise AssertionError(label + ": the competing operation unexpectedly succeeded")

        with ThreadPoolExecutor(max_workers=1) as pool:
            with registry.cursor() as cr:
                actor = api.Environment(cr, actor_id, context)
                rule = actor["gs25.receiving.shelf.rule"].browse(rule_id)
                if stock_first:
                    winner(rule)
                    actor.flush_all()
                else:
                    rule.layout_id._gs25_lock()
                future = pool.submit(loser)
                assert ready.wait(10), label
                with registry.cursor() as observer:
                    until = monotonic() + 12
                    while monotonic() < until:
                        observer.execute("SELECT cardinality(pg_blocking_pids(%s))", (shared["pid"],))
                        if observer.fetchone()[0]:
                            break
                        if future.done():
                            raise AssertionError((label, "no lock wait", future.result()))
                        sleep(0.03)
                    else:
                        raise AssertionError(label + ": PostgreSQL wait not observed")
                retrying(lambda: None if stock_first else winner(rule), actor)
            attempts, error = future.result(40)
        assert attempts >= 2, (label, attempts)
        with registry.cursor() as cr:
            check = api.Environment(cr, admin, context)
            rule = check["gs25.receiving.shelf.rule"].browse(rule_id)
            verify(rule)
        print("RC5_RACE PASS", label, "retries", attempts - 1, error, flush=True)

    def plan(rule):
        return rule.action_gs25_plan_shelf()

    def confirm(picking_id):
        return lambda rule: rule.env["stock.picking"].browse(picking_id).action_gs25_confirm_shelf()

    def docs(rule):
        return rule.env["stock.picking"].search([("gs25_shelf_rule_id", "=", rule.id)])

    def check_plan(quantity):
        def verify(rule):
            picking = docs(rule)
            assert len(picking) == 1 and picking.state not in ("done", "cancel")
            assert picking.move_ids.quantity == quantity and picking.move_ids.product_uom_qty == quantity
            assert sum(rule._gs25_quants(rule.storage_id).mapped("reserved_quantity")) == quantity
        return verify

    def check_confirm(rule):
        assert len(docs(rule)) == 1 and docs(rule).state == "done"
        assert sum(rule._gs25_quants(rule.storage_id).mapped("quantity")) == 0
        assert sum(rule._gs25_quants(rule.shelf_id).mapped("quantity")) == 20

    def pos(quantity):
        def sell(rule):
            imported = rule.env["gs25.pos.sale.import"].new({"name": tag, "company_id": company.id})
            picking = imported._gs25_create_sale_picking(rule.warehouse_id, {rule.product_id: quantity})
            assert picking.state == "done"
        return sell

    def scrap(quantity):
        def dispose(rule):
            doc = rule.env["stock.scrap"].create({
                "product_id": rule.product_id.id, "product_uom_id": rule.product_id.uom_id.id, "company_id": company.id,
                "location_id": rule.storage_id.id, "scrap_qty": quantity, "origin": tag,
            })
            doc.action_validate()
            assert doc.state == "done"
        return dispose

    def check_outside(rule):
        assert not docs(rule)
        assert sum(rule._gs25_quants(rule.storage_id).mapped("quantity")) == 0
        assert sum(rule._gs25_quants(rule.shelf_id).mapped("quantity")) == 0

    def change(rule):
        rule.write({"minimum_qty": 0})

    def check_change(rule):
        assert docs(rule).state not in ("done", "cancel")
        assert sum(rule._gs25_quants(rule.storage_id).mapped("reserved_quantity")) == 20
        assert sum(rule._gs25_quants(rule.shelf_id).mapped("quantity")) == 0

    def check_confirm_after_stock(rule):
        assert len(docs(rule)) == 1 and docs(rule).state == "done"
        assert sum(rule._gs25_quants(rule.storage_id).mapped("quantity")) == 0
        assert sum(rule._gs25_quants(rule.shelf_id).mapped("quantity")) == 15
        assert not sum(rule._gs25_quants(rule.storage_id).mapped("reserved_quantity"))

    compete("CREATE", employee, plan, plan, check_plan(20))
    compete("CONFIRM", employee, confirm(confirm_id), confirm(confirm_id), check_confirm)
    compete("AVAILABLE", employee, plan, plan, check_plan(8))
    compete("POS", manager, pos(20), plan, check_outside, stock_first=True)
    compete("SCRAP", manager, scrap(20), plan, check_outside, stock_first=True)
    compete("CONFIG", manager, change, confirm(change_id), check_change, stock_first=True)
    compete("POS_CONFIRM", manager, pos(5), confirm(pos_confirm_id), check_confirm_after_stock,
            stock_first=True, both_succeed=True)
    compete("SCRAP_CONFIRM", manager, scrap(5), confirm(scrap_confirm_id), check_confirm_after_stock,
            stock_first=True, both_succeed=True)
    print("RC5_RACE COMPLETE", tag, flush=True)


if "env" in globals():
    run(env)
