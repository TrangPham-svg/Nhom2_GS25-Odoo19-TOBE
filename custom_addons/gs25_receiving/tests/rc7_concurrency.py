"""Cross-module stock races on the approved test database."""
import base64
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from unittest import TestCase
from uuid import uuid4

from odoo import Command, api, fields
from odoo.exceptions import ValidationError
from odoo.service.model import retrying

from odoo.addons.gs25_receiving.tests.test_receiving_shelf import ShelfFixture


def run(env):
    if env.cr.dbname != "gs25_mis_test_replenishment":
        raise RuntimeError("Use gs25_mis_test_replenishment for RC-7 concurrency.")
    tag = "RC7-RACE-" + uuid4().hex[:8]
    company = env["res.company"].create({"name": tag, "gs25_auto_check": False})
    context = {"allowed_company_ids": company.ids, "tracking_disable": True, "no_reset_password": True}
    fixture = TestCase()
    fixture.env = env(context=context)
    db = fixture.env
    fixture.company = db["res.company"].browse(company.id)
    fixture.nvt, fixture.dw = db["stock.warehouse"].create([{
        "name": tag + code, "code": code, "company_id": company.id,
    } for code in ("NVT", "DW")])
    fixture.company.write({"gs25_store_warehouse_id": fixture.nvt.id, "gs25_central_warehouse_id": fixture.dw.id})
    employee, manager = db["res.users"].create([{
        "name": tag + role, "login": tag + role, "company_id": company.id, "company_ids": [Command.set(company.ids)],
        "group_ids": [Command.set([db.ref(group).id for group in groups])],
    } for role, groups in (
        ("user", ("gs25_date_check.group_gs25_date_check_user", "gs25_receiving.group_receiving_user")),
        ("manager", ("gs25_date_check.group_gs25_date_check_manager", "gs25_receiving.group_receiving_manager",
                     "gs25_replenishment.group_gs25_replenishment_manager")),
    )])
    fixture.employee, fixture.manager = employee, manager
    layout = ShelfFixture._shelf_layout(fixture)
    cases = {}
    for key in ("pos", "shelf"):
        product = db["product.product"].create({
            "name": tag + key, "default_code": tag + key, "is_storable": True,
            "tracking": "lot", "use_expiration_date": True,
        })
        lot = db["stock.lot"].create({
            "name": tag + key, "product_id": product.id, "company_id": company.id,
            "expiration_date": fields.Datetime.add(fields.Datetime.now(), days=20),
        })
        ShelfFixture._put(fixture, layout.storage_id, 5, product, lot)
        record = db["gs25.date.check.record"].with_user(employee).create({
            "lot_id": lot.id, "checked_quantity": 5, "quality_result": "bad",
            "proposed_action": "remove", "note": "Fixture RC7",
        })
        record.action_submit()
        if key == "pos":
            now = fields.Datetime.to_string(fields.Datetime.now())
            content = "receipt_ref,line_no,sale_datetime,product_code,quantity\n"
            content += f"{tag},1,{now},{product.default_code},5\n"
            other = db["gs25.pos.sale.import"].with_user(manager).create({
                "file_name": "rc7.csv", "file_data": base64.b64encode(content.encode()),
                "purpose": "stock",
            })
            other.action_check_data()
            assert other.line_ids.state == "valid", other.line_ids.message
        else:
            other = ShelfFixture._shelf_rule(fixture, layout, minimum=5, target=5, product=product)
        cases[key] = (record.id, other.id, other._name, lot.id, lot.expiration_date)
    manager_id, employee_id = manager.id, employee.id
    env.cr.commit()

    def compete(key, case_id, other_id, model, lot_id, expiry):
        ready = Event()
        other_pid = {}

        def contestant():
            with env.registry.cursor() as cr:
                actor = api.Environment(cr, manager_id if key == "pos" else employee_id, context)
                cr.execute("SELECT pg_backend_pid()")
                other_pid["pid"] = cr.fetchone()[0]
                attempts = 0

                def operation():
                    nonlocal attempts
                    attempts += 1
                    ready.set()
                    other = actor[model].browse(other_id)
                    if key == "pos":
                        other.action_process_stock()
                    else:
                        other.action_gs25_plan_shelf()

                try:
                    retrying(operation, actor)
                except ValidationError as error:
                    cr.rollback()
                    return attempts, str(error)
                raise AssertionError(f"{key}: competing stock operation unexpectedly succeeded")

        with ThreadPoolExecutor(max_workers=1) as pool:
            with env.registry.cursor() as cr:
                actor = api.Environment(cr, manager_id, context)
                record = actor["gs25.date.check.record"].browse(case_id)
                record.action_approve()
                actor["gs25.date.check.process.wizard"].create({
                    "record_id": case_id, "processing_note": "Xác nhận kiểm thử cạnh tranh",
                }).action_confirm_process()
                future = pool.submit(contestant)
                assert ready.wait(10), key
                with env.registry.cursor() as observer:
                    limit = monotonic() + 12
                    while monotonic() < limit:
                        observer.execute("SELECT cardinality(pg_blocking_pids(%s))", (other_pid["pid"],))
                        if observer.fetchone()[0]:
                            break
                        if future.done():
                            raise AssertionError((key, "no PostgreSQL lock", future.result()))
                        sleep(0.03)
                    else:
                        raise AssertionError((key, "lock timeout"))
                cr.commit()
            attempts, error = future.result(45)
        with env.registry.cursor() as cr:
            check = api.Environment(cr, manager_id, context)
            record = check["gs25.date.check.record"].browse(case_id)
            lot = check["stock.lot"].browse(lot_id)
            assert record.state == "done" and len(record.scrap_ids) == 1 and record.scrap_ids.state == "done"
            assert record.scrap_ids.scrap_qty == 5 and lot.expiration_date == expiry
            assert all(q.quantity == 0 and q.reserved_quantity == 0 for q in lot._get_gs25_nvt_quants())
            other = check[model].browse(other_id)
            if key == "pos":
                assert not other.picking_id and not any(other.line_ids.mapped("is_processed"))
            else:
                assert not check["stock.picking"].search_count([("gs25_shelf_rule_id", "=", other_id)])
        print("RC7_RACE PASS", key, "attempts", attempts, error, flush=True)

    for key, values in cases.items():
        compete(key, *values)


run(env)
