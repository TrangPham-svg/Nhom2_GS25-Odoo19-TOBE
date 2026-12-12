from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from .test_receiving import ReceivingFixture


class ReceivingStockFixture(ReceivingFixture):
    def _layout(self):
        Location = self.env["stock.location"]
        root = Location.create({
            "name": "Cách ly RC3 fixture", "usage": "view", "company_id": self.company.id,
            "location_id": self.nvt.view_location_id.id,
        })
        rejected, verification = Location.create([{
            "name": label, "usage": "internal", "company_id": self.company.id, "location_id": root.id,
        } for label in ("Không đạt", "Chờ xác minh")])
        return self.env["gs25.receiving.quarantine.config"].with_user(self.manager).create({
            "company_id": self.company.id, "root_id": root.id,
            "rejected_id": rejected.id, "verification_id": verification.id,
        })

    def _prepared(self, shipped, counted, accepted, rejected, product=None, lot=None, check="na", note=False):
        dispatch, receipt, move = self._chain([(shipped, lot)], product=product)
        receipt = self._start(receipt)
        self._count(receipt, counted)
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        if counted:
            receipt._gs25_current_quality().write(dict(self._qc_values(accepted, rejected, check), note=note))
        receipt.action_gs25_confirm_quality()
        return dispatch, receipt, move

    def _exceptions(self, receipt, kind):
        return receipt.gs25_exception_ids.filtered(lambda case: case.kind == kind)

    def _isolate(self, receipt, quantity, overlap=None):
        line = self._exceptions(receipt, "kd").line_ids
        line._gs25_isolate(quantity, "Đã tách riêng fixture", overlap is not None, overlap or 0)

    def _quant(self, location, product=None, lot=None):
        product = product or self.product
        quants = self.env["stock.quant"].search([
            ("location_id", "=", location.id), ("product_id", "=", product.id), ("lot_id", "=", lot.id if lot else False),
        ])
        return sum(quants.mapped("quantity")), sum(quants.mapped("reserved_quantity"))

    def _move_report(self, receipt, locations, product=None, lot=None):
        print("RC3_EVIDENCE", [(loc.complete_name, *self._quant(loc, product, lot)) for loc in locations],
              "NVT/IN:", receipt.name, "transfers:", receipt.sudo().gs25_inventory_transfer_ids.mapped("name"))


@tagged("post_install", "-at_install")
class TestReceivingStock(ReceivingStockFixture, TransactionCase):
    def test_w10_rc02_mixed_quality_groups_and_distinct_reasons(self):
        config = self._layout()
        _, receipt, _ = self._chain([(11, self.lots[0])], product=self.tracked)
        receipt = self._start(receipt)
        self._count(receipt, 10)
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        qc = receipt._gs25_current_quality()
        qc.write({
            "accepted_qty": 7, "failed_qty": 2, "verification_qty": 1, "lot_check": "match",
            "packaging": "issue", "seal": "na", "condition": "ok", "storage": "na",
        })
        reasons = self.env["gs25.receiving.quality.reason.allocation"].with_user(self.employee)
        packing = self.env.ref("gs25_receiving.quality_reason_packaging")
        condition = self.env.ref("gs25_receiving.quality_reason_condition")
        lot_reason = self.env.ref("gs25_receiving.quality_reason_lot")
        with self.assertRaisesRegex(ValidationError, "không được tính trùng"):
            reasons.create({"quality_id": qc.id, "bucket": "rejected", "reason_id": packing.id, "quantity": 3})
        reasons.create([
            {"quality_id": qc.id, "bucket": "rejected", "reason_id": packing.id, "quantity": 1},
            {"quality_id": qc.id, "bucket": "rejected", "reason_id": condition.id, "quantity": 1},
            {"quality_id": qc.id, "bucket": "verify", "reason_id": lot_reason.id, "quantity": 1},
        ])
        receipt.action_gs25_confirm_quality()
        kd = self._exceptions(receipt, "kd")
        fail = kd.line_ids.filtered(lambda line: line.hold_kind == "rejected")
        pending = kd.line_ids.filtered(lambda line: line.hold_kind == "verify")
        self.assertEqual((fail.quantity, pending.quantity), (2, 1))
        self.assertEqual(fail.quality_reason_ids, packing | condition)
        self.assertEqual(pending.quality_reason_ids, lot_reason)
        self.assertEqual(self._exceptions(receipt, "sl").line_ids.quantity, 1)
        with self.assertRaises(ValidationError):
            qc.reason_allocation_ids[0].write({"quantity": 2})
        fail._gs25_isolate(2, "Tách hàng rách", False, 0)
        pending._gs25_isolate(1, "Giữ xác minh", False, 0)
        receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        self.assertEqual((qc.gs25_sale_qty, qc.gs25_quarantine_qty, qc.gs25_unposted_qty), (7, 2, 1))
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, self.lots[0]), (7, 0))
        self.assertEqual(self._quant(config.rejected_id, self.tracked, self.lots[0]), (2, 0))
        self.assertEqual(self._quant(config.verification_id, self.tracked, self.lots[0]), (0, 0))
        self.assertEqual(self._quant(self.transit, self.tracked, self.lots[0]), (2, 0))
        report = self.env["gs25.receiving.report.quality"].search([("quality_id", "=", qc.id)])
        self.assertEqual((report.accepted_qty, report.rejected_qty, report.pending_qty), (7, 2, 1))

    def test_w10_core_forecast_tracks_confirmed_count_and_quality(self):
        self._layout()
        _, receipt, _ = self._chain([(30, None)], demand=35)

        def snapshot():
            row = self.nvt._gs25_qualified_forecast(self.product)[self.product.id]
            return row["eligible"], row["incoming"], row["forecast"]

        self.assertEqual(snapshot(), (0, 30, 30))
        receipt = self._start(receipt)
        self._count(receipt, 25)
        receipt.action_gs25_confirm_count()
        self.assertEqual(snapshot(), (0, 25, 25))
        receipt.action_gs25_prepare_quality()
        receipt._gs25_current_quality().write(self._qc_values(22, 3))
        receipt.action_gs25_confirm_quality()
        self.assertEqual(snapshot(), (0, 22, 22))
        self._isolate(receipt, 3)
        receipt.action_gs25_finalize_receipt()
        self.assertEqual(snapshot(), (0, 22, 22))
        receipt.action_gs25_store_accepted()
        self.assertEqual(snapshot(), (22, 0, 22))
        self.assertEqual(self._exceptions(receipt, "sl").line_ids.quantity, 5)
        self.assertEqual(self._quant(self.transit)[0], 5)

    def test_rc3_a_full_receipt_then_store(self):
        dispatch, receipt, _ = self._prepared(30, 30, 30, 0)
        self.assertEqual(self._quant(self.transit)[0], 30)
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (0, 0))
        self.assertTrue(receipt.gs25_can_finish_intake)
        receipt.action_gs25_finalize_receipt()
        store = receipt.sudo().gs25_inventory_transfer_ids
        self.assertEqual(store.gs25_inventory_destination, "store")
        self.assertEqual(receipt.gs25_receiving_state, "stock_pending")
        self.assertEqual(self._quant(self.transit), (0, 0))
        self.assertEqual(self._quant(self.nvt.wh_input_stock_loc_id), (30, 30))
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (0, 0))
        self.assertTrue(store.with_user(self.employee).has_access("read"))
        with self.assertRaises(ValidationError):
            store.button_validate()
        with self.assertRaises(ValidationError):
            store.action_cancel()
        with self.assertRaises(ValidationError):
            receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        self.assertEqual((dispatch.state, receipt.state, store.state, receipt.gs25_receiving_state),
                         ("done", "done", "done", "completed"))
        self.assertEqual(self._quant(self.nvt.wh_input_stock_loc_id), (0, 0))
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (30, 0))
        self.assertEqual(store.move_line_ids.gs25_receiving_quality_id, receipt._gs25_current_quality())
        self._move_report(receipt, [self.transit, self.nvt.wh_input_stock_loc_id, self.nvt.lot_stock_id])

    def test_rc3_b_shortage_and_hold_have_distinct_ledgers(self):
        config = self._layout()
        _, receipt, _ = self._prepared(30, 25, 22, 3)
        self._isolate(receipt, 3)
        before_docs = self.env["stock.picking"].search_count([("backorder_id", "=", receipt.id)])
        receipt.action_gs25_finalize_receipt()
        self.assertEqual(self._quant(self.transit)[0], 5)
        self.assertEqual(self._quant(self.nvt.wh_input_stock_loc_id), (22, 22))
        self.assertEqual(self._quant(config.rejected_id), (3, 0))
        self.assertEqual(self._quant(self.nvt.lot_stock_id)[0], 0)
        self.assertEqual(self._exceptions(receipt, "sl").line_ids.quantity, 5)
        self.assertEqual(self._exceptions(receipt, "sl").state, "draft")
        line = self._exceptions(receipt, "kd").line_ids
        self.assertEqual((line.stock_isolation_state, line.posted_isolation_qty, line.isolation_picking_id.state),
                         ("done", 3, "done"))
        self.assertEqual(self.env["stock.picking"].search_count([("backorder_id", "=", receipt.id)]), before_docs)
        self.assertEqual(line.isolation_picking_id.gs25_proposal_id, receipt.sudo().gs25_proposal_id)
        receipt.action_gs25_store_accepted()
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (22, 0))
        self.assertEqual(self._quant(config.rejected_id), (3, 0))
        self.env["ir.sequence"].create({"name": "SL RC3 fixture", "company_id": self.company.id,
                                        "code": "gs25.receiving.sl", "prefix": "SL-RC3-"})
        case = self._exceptions(receipt, "sl")
        case.line_ids.write({"reason": "Thiếu khi nhận, tiếp tục đối soát"})
        self._attach_count_video(case.picking_id)
        case.action_submit()
        case.with_user(self.manager).action_confirm()
        case.with_user(self.manager).action_forward()
        self.assertEqual(case.state, "sent_dw")
        self._move_report(receipt, [self.transit, self.nvt.wh_input_stock_loc_id, self.nvt.lot_stock_id, config.rejected_id])

    def test_rc3_c_all_rejected_or_nothing_received(self):
        config = self._layout()
        _, rejected, _ = self._prepared(10, 10, 0, 10)
        self._isolate(rejected, 10)
        rejected.action_gs25_finalize_receipt()
        self.assertEqual(rejected.gs25_receiving_state, "completed")
        self.assertEqual(rejected.sudo().gs25_inventory_transfer_ids.gs25_inventory_destination, "quarantine")
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (0, 0))
        self.assertEqual(self._quant(config.rejected_id), (10, 0))
        _, empty, _ = self._prepared(5, 0, 0, 0)
        with self.assertRaises(ValidationError):
            empty.action_gs25_finalize_receipt()
        self.assertFalse(empty.gs25_inventory_transfer_ids)
        self.assertEqual(self._quant(self.transit)[0], 5)
        self.assertEqual(self._exceptions(empty, "sl").line_ids.quantity, 5)

    def test_rc3_d_excess_overlap_requires_evidence_and_never_mints_stock(self):
        _, receipt, _ = self._prepared(30, 35, 33, 2)
        with self.assertRaisesRegex(ValidationError, "giao nhau"):
            receipt.action_gs25_finalize_receipt()
        self._isolate(receipt, 2, overlap=2)
        receipt.action_gs25_finalize_receipt()
        qc = receipt._gs25_current_quality()
        self.assertEqual((qc.gs25_sale_qty, qc.gs25_quarantine_qty, qc.gs25_unposted_qty), (30, 0, 5))
        self.assertFalse(self._exceptions(receipt, "kd").line_ids.isolation_picking_id)
        receipt.action_gs25_store_accepted()
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (30, 0))
        self.assertEqual(self._quant(self.transit), (0, 0))
        self.assertFalse(self.env["stock.quant"].search([
            ("product_id", "=", self.product.id), ("location_id", "in", (self.transit | self.nvt.lot_stock_id).ids),
            ("quantity", "<", 0),
        ]))

    def test_rc3_e_multi_lot_trace(self):
        config = self._layout()
        self.nvt.lot_stock_id.name = "Tồn kho"
        self.lots[0].removal_date = fields.Datetime.now() + timedelta(days=4)
        expiry = self.lots.mapped("expiration_date")
        removal = self.lots.mapped("removal_date")
        _, receipt, _ = self._chain([(8, self.lots[0]), (3, self.lots[1]), (2, self.lots[2])], product=self.tracked)
        receipt = self._start(receipt)
        for c in receipt._gs25_current_count():
            c.write({"is_counted": True, "counted_qty": c.shipped_qty})
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        for qc in receipt._gs25_current_quality():
            accept = qc.lot_id == self.lots[0]
            missing = qc.lot_id == self.lots[2]
            qc.write(dict(self._qc_values(qc.counted_qty if accept else 0, 0 if accept else qc.counted_qty,
                                          "missing" if missing else "match"), note="Quan sát fixture"))
        receipt.action_gs25_confirm_quality()
        valid_reject = self._exceptions(receipt, "kd").line_ids.filtered(lambda line: line.lot_id == self.lots[1])
        valid_reject._gs25_isolate(3, "Tách hàng kiểm thử", False, 0)
        receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, self.lots[0]), (8, 0))
        self.assertEqual(self._quant(config.rejected_id, self.tracked, self.lots[1]), (3, 0))
        self.assertEqual(self._quant(self.transit, self.tracked, self.lots[2])[0], 2)
        self.assertEqual(self.lots.mapped("expiration_date"), expiry)
        self.assertEqual(self.lots.mapped("removal_date"), removal)
        self.assertEqual(receipt.sudo().move_line_ids.lot_id, self.lots[:2])
        self.assertEqual(valid_reject.isolation_picking_id.sudo().move_line_ids.lot_id, self.lots[1])
        self._move_report(receipt, [self.nvt.lot_stock_id], self.tracked, self.lots[0])
        self._move_report(receipt, [config.rejected_id], self.tracked, self.lots[1])
        self._move_report(receipt, [self.transit], self.tracked, self.lots[2])

    def test_rc3_f_stock_changes_require_fresh_permissions_qc_and_layout(self):
        config = self._layout()
        _, receipt, _ = self._prepared(10, 9, 6, 3)
        self._isolate(receipt, 3)
        with self.assertRaises(AccessError):
            receipt.with_user(self.warehouse_user).action_gs25_finalize_receipt()
        with self.assertRaises(ValidationError):
            receipt.sudo()._action_done()
        with self.assertRaises(ValidationError):
            receipt.sudo().move_ids._action_done()
        with self.assertRaises(ValidationError):
            receipt.sudo().write({"state": "done"})
        self.env["stock.location"].browse(config.rejected_id.id).active = False
        with self.assertRaisesRegex(ValidationError, "Vị trí cách ly"):
            receipt.action_gs25_finalize_receipt()
        self.assertFalse(receipt.gs25_inventory_transfer_ids)
        self.assertEqual(self._quant(self.transit)[0], 10)
        self.env["stock.location"].browse(config.rejected_id.id).active = True
        receipt.with_user(self.manager)._gs25_reopen_receiving("quality", "Kiểm tra lại fixture")
        with self.assertRaisesRegex(ValidationError, "chốt kiểm đếm và QC"):
            receipt.action_gs25_finalize_receipt()

    def test_rc3_g_hsd_revisited_before_both_native_steps(self):
        _, receipt, _ = self._prepared(5, 5, 5, 0, self.tracked, self.lots[0], "match")
        expiry = self.lots[0].expiration_date
        self.lots[0].expiration_date = fields.Datetime.now() - timedelta(days=1)
        with self.assertRaisesRegex(ValidationError, "hạn sử dụng"):
            receipt.action_gs25_finalize_receipt()
        self.lots[0].expiration_date = expiry
        policy = self.env["gs25.receiving.expiry.policy"].with_user(self.manager).create({
            "company_id": self.company.id, "product_id": self.tracked.id, "minimum_days": 30,
        })
        with self.assertRaisesRegex(ValidationError, "hạn sử dụng"):
            receipt.action_gs25_finalize_receipt()
        policy.minimum_days = 0
        receipt.action_gs25_finalize_receipt()
        policy.minimum_days = 30
        with self.assertRaisesRegex(ValidationError, "hạn sử dụng"):
            receipt.action_gs25_store_accepted()
        self.assertEqual(self._quant(self.nvt.wh_input_stock_loc_id, self.tracked, self.lots[0]), (5, 5))
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, self.lots[0]), (0, 0))

    def test_rc3_h_wizard_rejects_changed_revisions_and_layout(self):
        config = self._layout()
        _, receipt, _ = self._prepared(10, 10, 7, 3)
        self._isolate(receipt, 3)
        action = receipt.action_gs25_open_intake()
        wizard = self.env[action["res_model"]].with_user(self.employee).browse(action["res_id"])
        self.assertIn("lưu kho 7.0", wizard.summary)
        replacement = self.env["stock.location"].create({
            "name": "Thay vị trí KĐ fixture", "usage": "internal", "location_id": config.root_id.id,
            "company_id": self.company.id,
        })
        config.rejected_id = replacement
        with self.assertRaisesRegex(ValidationError, "Cấu hình cách ly đã đổi"):
            wizard.action_confirm()
        action = receipt.action_gs25_open_intake()
        wizard = self.env[action["res_model"]].with_user(self.employee).browse(action["res_id"])
        receipt.with_user(self.manager)._gs25_reopen_receiving("recount", "Đếm lại fixture")
        with self.assertRaisesRegex(ValidationError, "Kết quả kiểm đếm hoặc QC đã đổi"):
            wizard.action_confirm()
        self.assertEqual(self._quant(self.transit)[0], 10)
        self.assertFalse(receipt.gs25_inventory_transfer_ids)

    def test_rc3_i_wrong_product_and_extra_have_no_stock_source(self):
        _, receipt, _ = self._chain([(10, None)])
        receipt = self._start(receipt)
        receipt._gs25_current_count().write({"actual_product_id": self.other.id, "is_counted": True, "counted_qty": 9})
        self.env["gs25.receiving.count.line"].with_user(self.employee).create({
            "picking_id": receipt.id, "actual_product_id": self.other.id, "is_counted": True, "counted_qty": 1,
        })
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        for qc in receipt._gs25_current_quality():
            qc.write(self._qc_values(0, qc.counted_qty))
        receipt.action_gs25_confirm_quality()
        self.assertEqual(set(self._exceptions(receipt, "sl").line_ids.mapped("kind")), {"wrong", "extra"})
        with self.assertRaisesRegex(ValidationError, "Chưa có lượng đủ căn cứ"):
            receipt.action_gs25_finalize_receipt()
        self.assertEqual(self._quant(self.transit)[0], 10)
        self.assertFalse(self.env["stock.quant"].search([("product_id", "=", self.other.id)]))

    def _orderpoint(self, product, minimum=1, maximum=10):
        route = self.env["stock.route"].search([
            ("supplied_wh_id", "=", self.nvt.id), ("supplier_wh_id", "=", self.dw.id),
        ], limit=1)
        return self.env["stock.warehouse.orderpoint"].create({
            "gs25_is_replenishment": True, "product_id": product.id, "warehouse_id": self.nvt.id,
            "location_id": self.nvt.lot_stock_id.id, "route_id": route.id,
            "product_min_qty": minimum, "product_max_qty": maximum, "company_id": self.company.id,
        })

    def test_rc3_j_actual_dx_native_store_forecast_and_pos(self):
        config = self._layout()
        proposal = self._proposal(self.product, 10)
        point = self._orderpoint(self.product, 8, 10)
        self.env["stock.quant"]._update_available_quantity(self.product, self.dw.lot_stock_id, 25)
        proposal.line_ids.with_context(gs25_proposal_line_internal=True).write({"orderpoint_id": point.id})
        proposal._gs25_write_internal({"state": "approved"})
        manager = self.env["res.users"].create({
            "name": "Quản lý RP RC3 fixture", "login": "fixture_rp_rc3_manager", "company_id": self.company.id,
            "company_ids": [Command.set(self.company.ids)],
            "group_ids": [Command.link(self.env.ref("gs25_replenishment.group_gs25_replenishment_manager").id)],
        })
        proposal.with_user(manager).action_create_supply_order()
        dispatch = proposal.picking_ids.filtered(lambda picking: picking.picking_type_id == self.dw.out_type_id)
        receipt = proposal.picking_ids.filtered("gs25_receipt_scope")
        original_store = proposal.picking_ids.filtered(lambda p: p.picking_type_id == self.nvt.store_type_id)
        dispatch.action_assign()
        self._handover_dispatch(dispatch)
        receipt = self._start(receipt)
        self._count(receipt, 10)
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        receipt._gs25_current_quality().write(self._qc_values(7, 3))
        receipt.action_gs25_confirm_quality()
        self._isolate(receipt, 3)
        receipt.action_gs25_finalize_receipt()
        store = receipt.sudo().gs25_inventory_transfer_ids.filtered(lambda p: p.gs25_inventory_destination == "store")
        if original_store:
            self.assertEqual(store, original_store)
        self.assertEqual(store.move_ids.product_uom_qty, 7)
        self.assertEqual(store.move_ids.quantity, 7)
        self.assertEqual(self._quant(self.nvt.wh_input_stock_loc_id), (7, 7))
        point.invalidate_recordset(["qty_forecast"])
        self.assertEqual(point.qty_forecast, 7)
        receipt.action_gs25_store_accepted()
        self.assertEqual(store.move_ids.gs25_proposal_line_id, proposal.line_ids)
        self.assertEqual(store.gs25_proposal_id, proposal)
        self.assertEqual(self._quant(config.rejected_id), (3, 0))
        point.invalidate_recordset(["qty_forecast"])
        self.assertEqual(point.qty_forecast, 7)
        self.assertEqual(point._gs25_get_suggested_qty(), 3)
        Pos = self.env["gs25.pos.sale.import"].new({"name": "POS RC3 fixture", "company_id": self.company.id})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            Pos._gs25_create_sale_picking(self.nvt, {self.product: 8})
        picking = Pos._gs25_create_sale_picking(self.nvt, {self.product: 7})
        self.assertEqual(picking.state, "done")
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (0, 0))
        self.assertEqual(self._quant(config.rejected_id), (3, 0))

    def test_rc3_k_date_check_sale_lot_and_quarantine_exclusion(self):
        if "gs25.date.check.record" not in self.env:
            self.skipTest("Date Check chưa được cài trên database kiểm thử.")
        config = self._layout()
        self.nvt.lot_stock_id.name = "Tồn kho"
        expires = self.lots[0].expiration_date
        _, receipt, _ = self._prepared(10, 10, 7, 3, self.tracked, self.lots[0], "match")
        self._isolate(receipt, 3)
        receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        lot = self.lots[0]
        lot.invalidate_recordset()
        self.assertEqual((lot.gs25_nvt_quantity, lot.expiration_date), (7, expires))
        self.assertEqual(lot._get_gs25_nvt_quants().location_id, self.nvt.lot_stock_id)
        self.assertEqual(self._quant(config.rejected_id, self.tracked, lot), (3, 0))
        DateCheck = self.env["gs25.date.check.record"].new({"lot_id": lot.id})
        scrap = self.env["stock.scrap"].search_count([("lot_id", "=", lot.id)])
        with self.assertRaises(ValidationError):
            DateCheck._gs25_create_scraps(lot._get_gs25_nvt_quants(), 8, lot.product_id.uom_id.rounding)
        self.assertEqual(self.env["stock.scrap"].search_count([("lot_id", "=", lot.id)]), scrap)
        self.assertEqual(self._quant(config.rejected_id, self.tracked, lot), (3, 0))

    def test_rc3_l_partial_native_failure_rolls_back_all_transfers(self):
        config = self._layout()
        _, receipt, _ = self._prepared(10, 10, 7, 3)
        self._isolate(receipt, 3)
        native_done = type(receipt)._gs25_native_done

        def fail_after_quarantine(transfer):
            native_done(transfer)
            if transfer.gs25_inventory_destination == "quarantine":
                raise ValidationError("Injected RC3 rollback fixture")

        with patch.object(type(receipt), "_gs25_native_done", fail_after_quarantine):
            with self.assertRaisesRegex(ValidationError, "Injected RC3 rollback fixture"):
                receipt.action_gs25_finalize_receipt()
        self.assertNotEqual(receipt.state, "done")
        self.assertEqual(self._quant(self.transit)[0], 10)
        self.assertEqual(self._quant(self.nvt.wh_input_stock_loc_id), (0, 0))
        self.assertEqual(self._quant(config.rejected_id), (0, 0))
        self.assertFalse(receipt.gs25_inventory_transfer_ids)
        self.assertFalse(self._exceptions(receipt, "kd").line_ids.isolation_picking_id)

    def test_rc3_m_multi_shipment_same_dx_and_different_uom(self):
        kg = self.env.ref("uom.product_uom_kgm")
        weighted = self.env["product.product"].create({"name": "RC3 fixture kg", "is_storable": True, "uom_id": kg.id})
        Proposal = self.env["gs25.replenishment.proposal"].with_context(gs25_proposal_internal=True)
        proposal = Proposal.create({
            "warehouse_id": self.nvt.id,
            "line_ids": [Command.create({"product_id": product.id, "suggested_qty": qty, "approved_qty": qty})
                         for product, qty in ((self.product, 30), (weighted, 3))],
        })
        proposal._gs25_write_internal({"name": "DX-RC3-%s" % proposal.id, "state": "ordered"})
        for product, shipped, counted in ((self.product, 20, 20), (self.product, 10, 8), (weighted, 3, 3)):
            _, receipt, _ = self._chain([(shipped, None)], proposal=proposal, product=product)
            receipt = self._start(receipt)
            self._count(receipt, counted)
            receipt.action_gs25_confirm_count()
            receipt.action_gs25_prepare_quality()
            receipt._gs25_current_quality().write(self._qc_values(counted))
            receipt.action_gs25_confirm_quality()
            receipt.action_gs25_finalize_receipt()
            receipt.action_gs25_store_accepted()
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (28, 0))
        self.assertEqual(self._quant(self.transit)[0], 2)
        self.assertEqual(self._quant(self.nvt.lot_stock_id, weighted), (3, 0))
        self.assertEqual(self._quant(self.transit, weighted), (0, 0))

    def test_rc3_n_preserves_existing_restricted_store_and_reservation(self):
        config = self._layout()
        _, receipt, incoming = self._prepared(10, 9, 6, 3)
        self._isolate(receipt, 3)
        # Model an existing standard STOR that has reserved Input stock before this receipt posts.
        incoming._push_apply()
        store = incoming.move_dest_ids.picking_id
        self.assertTrue(store)
        self.env["stock.quant"]._update_available_quantity(self.product, self.nvt.wh_input_stock_loc_id, 2)
        move = store.move_ids
        self.env["stock.move.line"].create({
            "move_id": move.id, "picking_id": store.id, "company_id": self.company.id,
            "product_id": self.product.id, "product_uom_id": self.product.uom_id.id,
            "location_id": self.nvt.wh_input_stock_loc_id.id, "location_dest_id": self.nvt.lot_stock_id.id,
            "quantity": 2,
        })
        self.assertEqual(self._quant(self.nvt.wh_input_stock_loc_id), (2, 2))
        receipt.action_gs25_finalize_receipt()
        self.assertIn(store, receipt.sudo().gs25_inventory_transfer_ids)
        self.assertEqual((move.product_uom_qty, move.quantity), (6, 6))
        self.assertEqual(self._quant(self.nvt.wh_input_stock_loc_id), (8, 6))
        self.assertEqual(self._quant(config.rejected_id), (3, 0))
        receipt.action_gs25_store_accepted()
        self.assertEqual(self._quant(self.nvt.wh_input_stock_loc_id), (2, 0))
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (6, 0))

    def test_rc3_o_outside_company_and_wrong_warehouse(self):
        config = self._layout()
        _, receipt, _ = self._prepared(10, 10, 7, 3)
        self._isolate(receipt, 3)
        another = self.env["res.company"].create({"name": "Công ty ngoài phạm vi RC3"})
        other_user = self.env["res.users"].create({
            "name": "Nhân viên ngoài phạm vi RC3", "login": "fixture_rc3_outside",
            "company_id": another.id, "company_ids": [Command.set(another.ids)],
            "group_ids": [Command.link(self.env.ref("gs25_receiving.group_receiving_user").id)],
        })
        with self.assertRaises(AccessError):
            receipt.with_user(other_user).with_context(allowed_company_ids=another.ids).action_gs25_finalize_receipt()
        config.root_id.sudo().location_id = self.dw.view_location_id
        with self.assertRaisesRegex(ValidationError, "Vị trí cách ly"):
            receipt.action_gs25_finalize_receipt()
        self.assertEqual(self._quant(self.transit)[0], 10)
        self.assertFalse(receipt.gs25_inventory_transfer_ids)
