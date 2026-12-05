"""Run using Odoo Shell with independent PostgreSQL transactions on the isolated RC11 database."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from odoo import Command, api
from odoo.exceptions import ValidationError
from odoo.service.model import retrying

from .test_pos_shelf import TestReceivingPosShelf


def run(env):
    if env.cr.dbname != "gs25_fix_deploy_01":
        raise RuntimeError("Chỉ chạy kiểm thử RC11 trên database diễn tập cách ly.")

    tag = "RC11-RACE-" + uuid4().hex[:8]
    fixture = TestReceivingPosShelf("test_rc11_partial_shortage_rolls_back_then_same_file_succeeds")
    fixture.company = env["res.company"].create({"name": tag, "gs25_auto_check": False})
    context = {"allowed_company_ids": fixture.company.ids, "tracking_disable": True, "no_reset_password": True}
    fixture.env = db = env(context=context)
    fixture.dw, fixture.nvt = db["stock.warehouse"].create([
        {"name": tag + " " + code, "code": code, "company_id": fixture.company.id} for code in ("DW", "NVT")
    ])
    fixture.nvt.write({"reception_steps": "two_steps", "resupply_wh_ids": [Command.link(fixture.dw.id)]})
    fixture.company.write({"gs25_store_warehouse_id": fixture.nvt.id, "gs25_central_warehouse_id": fixture.dw.id})
    manager = db.ref("gs25_replenishment.group_gs25_replenishment_manager")
    receiving = db.ref("gs25_receiving.group_receiving_manager")
    actors = db["res.users"].create([{
        "name": tag + str(number), "login": tag + str(number), "company_id": fixture.company.id,
        "company_ids": [Command.set(fixture.company.ids)], "group_ids": [Command.set((manager | receiving).ids)],
    } for number in range(2)])
    fixture.manager = actors[0]
    layout = fixture._shelf_layout()

    for scenario in ("stock", "same_file", "same_sale_key"):
        product = db["product.product"].create({
            "name": tag + " " + scenario, "default_code": tag + "-" + scenario, "is_storable": True,
        })
        fixture._put(layout.shelf_id, 10, product)
        fixture._put(layout.storage_id, 10, product)
        receipt = tag + "-" + scenario
        file_a = fixture._pos_file(receipt, [(product, 6)])
        if scenario == "stock":
            file_b = fixture._pos_file(receipt + "-2", [(product, 6)])
        elif scenario == "same_sale_key":
            file_b = fixture._pos_file(receipt, [(product, 5)])
        else:
            file_b = file_a
        batch_ids = (file_a.id, file_b.id)
        actor_ids = tuple(actors.ids)
        shelf_id, storage_id, product_id = layout.shelf_id.id, layout.storage_id.id, product.id
        env.cr.commit()
        gate = Barrier(2)

        def process(index):
            with env.registry.cursor() as cr:
                worker = api.Environment(cr, actor_ids[index], context)
                batch_id = batch_ids[index]
                cr.execute("SELECT pg_backend_pid(), state FROM gs25_pos_sale_import WHERE id = %s", (batch_id,))
                pid, state = cr.fetchone()
                assert state == "checked"
                gate.wait(timeout=15)
                attempts = 0

                def apply():
                    nonlocal attempts
                    attempts += 1
                    return worker["gs25.pos.sale.import"].browse(batch_id).action_process_stock()

                try:
                    retrying(apply, worker)
                    cr.commit()
                    return index, "done", pid, attempts
                except ValidationError as error:
                    cr.rollback()
                    return index, str(error), pid, attempts

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(process, range(2)))
        assert results[0][2] != results[1][2], results
        winner = next(result for result in results if result[1] == "done")
        loser = results[1 - winner[0]]
        expected = {
            "stock": "thiếu 2",
            "same_file": "Chỉ cập nhật tồn kho cho phiếu đã kiểm tra",
            "same_sale_key": "Không có dòng bán hàng hợp lệ",
        }
        assert expected[scenario] in loser[1], results
        with env.registry.cursor() as cr:
            audit = api.Environment(cr, env.uid, context)
            batches = audit["gs25.pos.sale.import"].browse(sorted(set(batch_ids)))
            done = batches.filtered(lambda batch: batch.state == "done")
            assert len(done) == 1 and batches.picking_id == done.picking_id
            assert done.picking_id.state == "done" and done.line_ids.is_processed
            assert done.picking_id.move_line_ids.location_id.id == shelf_id
            assert len(audit["stock.picking"].search([
                ("company_id", "=", fixture.company.id), ("origin", "in", batches.mapped("name")),
            ])) == 1
            assert not (batches - done).line_ids.filtered("is_processed")
            sold = done.line_ids.quantity
            Quant = audit["stock.quant"]
            product = audit["product.product"].browse(product_id)
            shelf, storage = audit["stock.location"].browse([shelf_id, storage_id])
            assert Quant._get_available_quantity(product, shelf, strict=True) == 10 - sold
            assert Quant._get_available_quantity(product, storage, strict=True) == 10
        print("RC11_CONCURRENT_PASS", scenario, "sold", sold, "attempts", [r[3] for r in results], flush=True)
