from datetime import timedelta
from base64 import b64decode

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


# Two VP8 frames rendered from solid colors for testing native attachment playback.
COUNT_VIDEO = b64decode(
    "GkXfo59ChoEBQveBAULygQRC84EIQoKEd2VibUKHgQJChYECGFOAZ0DDFUmpZrAq17GDD0JARImIQI9AAAAAAABNgIxH"
    "UzI1IGZpeHR1cmVXQYxHUzI1IGZpeHR1cmUWVK5rm66Z14EBc8WBAYOBAYaFVl9WUDjghrCBELqBEB9DtnXp54EAo7CBAA"
    "CAkAEAnQEqEAAQAAFAJiWgAnS6AAOYAP7wUx/o+uEWRl/+xm/+ej/89H+oYACjsoEB9IDQAQCdASoQABAAAUAmJaACdLoB"
    "+AADsAD++LUX/zNDPJR5cP/SbPE2eJs+AAAA"
)

class ReceivingFixture:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env["res.company"].create({"name": "GS25 RC1 fixture", "gs25_auto_check": False})
        cls.env = cls.env(context={"allowed_company_ids": [cls.company.id], "tracking_disable": True,
                                   "no_reset_password": True})
        Warehouse = cls.env["stock.warehouse"]
        cls.dw = Warehouse.create({"name": "Kho tổng kiểm thử", "code": "DW", "company_id": cls.company.id})
        cls.nvt = Warehouse.create({"name": "Cửa hàng kiểm thử", "code": "NVT", "company_id": cls.company.id})
        cls.nvt.write({"reception_steps": "two_steps", "resupply_wh_ids": [Command.link(cls.dw.id)]})
        cls.company.write({"gs25_store_warehouse_id": cls.nvt.id, "gs25_central_warehouse_id": cls.dw.id})
        cls.transit = cls.env["stock.location"].create({
            "name": "Trung chuyển RC1 fixture", "usage": "transit", "company_id": cls.company.id,
        })
        cls.product = cls.env["product.product"].create({"name": "Hàng RC1", "is_storable": True})
        cls.other = cls.env["product.product"].create({"name": "Hàng ngoài danh sách", "is_storable": True})
        category = cls.env["product.category"].create({"name": "Nhóm sản phẩm Receiving fixture"})
        cls.tracked = cls.env["product.product"].create({
            "name": "Sandwich RC1", "is_storable": True, "tracking": "lot", "use_expiration_date": True,
            "categ_id": category.id,
        })
        cls.lots = cls.env["stock.lot"].create([
            {"name": name, "product_id": cls.tracked.id, "company_id": cls.company.id,
             "expiration_date": fields.Datetime.now() + timedelta(days=10)}
            for name in ("Lô A fixture", "Lô B fixture", "Lô C fixture")
        ])
        cls.employee = cls._make_user("user")
        cls.manager = cls._make_user("manager")
        cls.warehouse_user = cls._make_user("warehouse")

    @classmethod
    def _make_user(cls, role):
        groups = cls.env.ref("gs25_receiving.group_receiving_" + role) | cls.env.ref("base.group_user")
        return cls.env["res.users"].create({
            "name": "Receiving " + role, "login": "fixture_rc1_" + role, "company_id": cls.company.id,
            "company_ids": [Command.set(cls.company.ids)], "group_ids": [Command.set(groups.ids)],
        })

    def _proposal(self, product, ordered):
        Model = self.env["gs25.replenishment.proposal"].with_context(gs25_proposal_internal=True)
        proposal = Model.create({
            "warehouse_id": self.nvt.id,
            "line_ids": [Command.create({
                "product_id": product.id, "suggested_qty": ordered, "approved_qty": ordered,
            })],
        })
        proposal._gs25_write_internal({"name": "DX-RC1-%s" % proposal.id, "state": "ordered"})
        return proposal

    def _chain(self, quantities, proposal=None, product=None, demand=None, dispatch_now=True):
        product = product or self.product
        shipped = sum(qty for qty, _lot in quantities)
        proposal = proposal or self._proposal(product, shipped)
        Picking = self.env["stock.picking"]
        dispatch = Picking.create({
            "picking_type_id": self.dw.out_type_id.id, "location_id": self.dw.lot_stock_id.id,
            "location_dest_id": self.transit.id, "gs25_proposal_id": proposal.id,
        })
        receipt = Picking.create({
            "picking_type_id": self.nvt.in_type_id.id, "location_id": self.transit.id,
            "location_dest_id": self.nvt.wh_input_stock_loc_id.id, "gs25_proposal_id": proposal.id,
        })
        Move = self.env["stock.move"]
        def make_move(pick, qty, origin=None):
            return Move.create({
                "picking_id": pick.id, "company_id": self.company.id,
                "location_id": pick.location_id.id, "location_dest_id": pick.location_dest_id.id,
                "product_id": product.id, "product_uom_qty": qty, "product_uom": product.uom_id.id,
                "gs25_proposal_id": proposal.id,
                "gs25_proposal_line_id": proposal.line_ids.filtered(lambda line: line.product_id == product).id,
                "move_orig_ids": [Command.link(origin.id)] if origin else [],
            })
        out_move = make_move(dispatch, shipped)
        in_move = make_move(receipt, demand or shipped, out_move)
        for qty, lot in quantities:
            self.env["stock.quant"]._update_available_quantity(
                product, self.dw.lot_stock_id, qty, lot_id=lot or self.env["stock.lot"],
            )
        dispatch.action_confirm()
        receipt.action_confirm()
        dispatch.action_assign()
        self.assertEqual(out_move.quantity, shipped)
        if dispatch_now:
            self._handover_dispatch(dispatch)
            self.assertEqual(dispatch.state, "done")
        return dispatch, receipt, in_move

    def _check_dispatch(self, dispatch):
        dispatch.action_gs25_receive_dispatch()
        dispatch.write({
            "gs25_check_items": True, "gs25_check_lots": True,
            "gs25_check_packaging": True, "gs25_check_ready": True,
        })
        dispatch.action_gs25_check_dispatch()

    def _handover_dispatch(self, dispatch):
        self._check_dispatch(dispatch)
        return dispatch.with_context(skip_backorder=True, skip_sms=True).button_validate()

    def _start(self, picking, actor=None):
        actor = actor or self.employee
        picking = picking.with_user(actor)
        action = picking.action_gs25_start_receiving()
        self.env[action["res_model"]].with_user(actor).with_context(**action["context"]).create({
            "handover": "Đã đối chiếu chuyến thử", "note": "Kiểm thử RC-1",
        }).action_confirm()
        return picking

    def _count(self, receipt, quantity=10):
        lines = receipt._gs25_current_count()
        lines.write({"counted_qty": quantity, "is_counted": True})
        return lines

    def _attach_count_video(self, receipt, contents=COUNT_VIDEO):
        receipt = receipt.with_user(receipt.gs25_received_by)
        action = receipt.action_gs25_add_count_video()
        wizard = receipt.env[action["res_model"]].browse(action["res_id"])
        file = receipt.env["ir.attachment"].create({
            "name": "kiem-dem-fixture.webm", "raw": contents, "res_model": wizard._name, "res_id": wizard.id,
        })
        wizard.attachment_ids = [Command.link(file.id)]
        wizard.action_confirm()
        return file

    def _qc_values(self, accepted, rejected=0, lot_check="na"):
        return {
            "accepted_qty": accepted, "rejected_qty": rejected, "lot_check": lot_check,
            "packaging": "ok", "seal": "na", "condition": "ok", "storage": "na",
            "reason_ids": [Command.set(self.env.ref("gs25_receiving.quality_reason_condition").ids)] if rejected else [],
        }


@tagged("post_install", "-at_install")
class TestReceiving(ReceivingFixture, TransactionCase):
    def test_w10_rp02_partial_native_backorder_and_trip_shortage(self):
        dispatch, receipt, _move = self._chain([(30, None)], dispatch_now=False)
        self.warehouse_user.group_ids = [Command.link(
            self.env.ref("gs25_replenishment.group_gs25_replenishment_central").id,
        )]
        dw = dispatch.with_user(self.warehouse_user)
        with self.assertRaises(AccessError):
            dispatch.with_user(self.manager).action_gs25_receive_dispatch()
        with self.assertRaises(AccessError):
            dw.write({"gs25_dispatch_handed_at": fields.Datetime.now()})
        with self.assertRaises(ValidationError):
            dw.with_context(skip_backorder=True).button_validate()
        dw.move_ids.quantity = 25
        self._check_dispatch(dw)
        button = dw.with_context(skip_sms=True).button_validate()
        self.assertEqual(button["res_model"], "stock.backorder.confirmation")
        self.env[button["res_model"]].with_user(self.warehouse_user).with_context(
            **button["context"]
        ).create({}).process()
        self.assertEqual((dispatch.state, dispatch.gs25_dispatch_carrier), ("done", "Samsung SDS"))
        self.assertEqual(dispatch.gs25_dispatch_handed_by, self.warehouse_user)
        self.assertEqual(len(dispatch.backorder_ids), 1)
        self.assertEqual(dispatch.backorder_ids.move_ids.product_uom_qty, 5)
        self.assertFalse(dispatch.backorder_ids.gs25_dispatch_received_at)
        self.assertTrue(receipt.gs25_dispatch_ready)
        self.assertEqual(dispatch.backorder_ids.move_ids.move_dest_ids.picking_id, receipt.backorder_ids)
        self.assertEqual(receipt.backorder_ids.move_ids.product_uom_qty, 5)
        self.assertEqual(receipt.gs25_notified_dispatch_ids, dispatch)
        receiving = self._start(receipt)
        count = self._count(receiving, 23)
        receiving.action_gs25_confirm_count()
        self.assertEqual((count.ordered_qty, count.shipped_qty, count.counted_qty, count.dx_unshipped_qty),
                         (30, 25, 23, 5))
        self.assertEqual(receiving.gs25_exception_ids.filtered(lambda case: case.kind == "sl").line_ids.quantity, 2)
        receiving.action_gs25_prepare_quality()
        receiving._gs25_current_quality().write(self._qc_values(23))
        receiving.action_gs25_confirm_quality()
        receiving.action_gs25_finalize_receipt()
        receiving.action_gs25_store_accepted()
        self.assertEqual(receipt.backorder_ids.state, "waiting")
        with self.assertRaises(AccessError):
            dw.move_line_ids.write({"quantity": 26})
        with self.assertRaises(ValidationError):
            dw.action_gs25_receive_dispatch()
        dw.button_validate()
        self.assertEqual(len(dispatch.backorder_ids), 1)

    def test_w10_rp02_rechecks_expiry_and_policy_at_issue(self):
        dispatch, _, _ = self._chain([(2, self.lots[0])], product=self.tracked, dispatch_now=False)
        self._check_dispatch(dispatch)
        policy = self.env["gs25.receiving.expiry.policy"].create({
            "company_id": self.company.id, "product_id": self.tracked.id, "minimum_days": 30,
        })
        with self.assertRaisesRegex(ValidationError, "ngưỡng"):
            dispatch.with_context(skip_backorder=True).button_validate()
        self.assertFalse(dispatch.gs25_dispatch_handed_at)
        policy.minimum_days = 0
        self.lots[0].expiration_date = fields.Datetime.now() - timedelta(days=1)
        with self.assertRaisesRegex(ValidationError, "Hết hạn"):
            dispatch.with_context(skip_backorder=True).button_validate()
        self.lots[0].expiration_date = False
        with self.assertRaisesRegex(ValidationError, "Thiếu HSD"):
            dispatch.with_context(skip_backorder=True).button_validate()
        self.assertFalse(dispatch.gs25_dispatch_handed_at)

    def test_w10_rp02_refresh_fefo_ignores_reserved_and_excluded_stock(self):
        later, earlier, excluded = self.lots
        dispatch, _, _ = self._chain([(4, later)], product=self.tracked, dispatch_now=False)
        dispatch.action_gs25_receive_dispatch()
        now = fields.Datetime.now()
        later.removal_date = now + timedelta(days=8)
        earlier.removal_date = now + timedelta(days=3)
        excluded.removal_date = now + timedelta(days=1)
        quant = self.env["stock.quant"]
        quant._update_available_quantity(self.tracked, self.dw.lot_stock_id, 3, lot_id=earlier)
        quant._update_available_quantity(self.tracked, self.dw.lot_stock_id, 4, lot_id=excluded)
        self.env["stock.scrap"].create({
            "company_id": self.company.id, "location_id": self.dw.lot_stock_id.id,
            "product_id": self.tracked.id, "lot_id": excluded.id, "scrap_qty": 1,
        })
        competing = self.env["stock.move"].create({
            "company_id": self.company.id, "product_id": self.tracked.id, "product_uom": self.tracked.uom_id.id,
            "product_uom_qty": 1, "location_id": self.dw.lot_stock_id.id, "location_dest_id": self.transit.id,
        })
        competing._action_confirm()
        competing._do_unreserve()
        self.dw._gs25_reserve_qualified_move(competing, [(self.dw.lot_stock_id.id, earlier.id, 1)])
        dispatch.action_gs25_reserve_dispatch()
        actual = {row.lot_id.id: row.quantity for row in dispatch.move_line_ids}
        self.assertEqual(actual, {earlier.id: 2, later.id: 2})
        self.assertFalse(dispatch.gs25_check_ready)
        dispatch.write({
            "gs25_check_items": True, "gs25_check_lots": True,
            "gs25_check_packaging": True, "gs25_check_ready": True,
        })
        dispatch.action_gs25_check_dispatch()
        dispatch.with_context(skip_backorder=True, skip_sms=True).button_validate()
        self.assertEqual(dispatch.state, "done")
        self.assertEqual(competing.quantity, 1)

    def test_application_and_roles(self):
        self.assertEqual(self.env.ref("gs25_receiving.menu_receiving_root").name, "GS25 Nhập kho và kiểm đếm")
        self.assertTrue(self.manager.has_group("gs25_receiving.group_receiving_user"))
        self.assertFalse(self.employee.has_group("stock.group_stock_user"))
        self.assertFalse(self.warehouse_user.has_group("gs25_receiving.group_receiving_user"))
        self.assertFalse(self.employee.has_group("gs25_receiving.group_receiving_manager"))
        reports = self.env.ref("gs25_receiving.menu_receiving_reports")
        self.assertTrue(reports.active)
        self.assertEqual(reports.group_ids, self.env.ref("gs25_receiving.group_receiving_manager")
                         | self.env.ref("base.group_system"))

    def test_scope_real_dispatch_and_notifications(self):
        dispatch, receipt, move = self._chain([(10, None)])
        self.assertTrue(receipt.gs25_receipt_scope)
        self.assertEqual(receipt.gs25_dispatch_ids, dispatch)
        self.assertEqual(receipt.gs25_proposal_id, move.gs25_proposal_id)
        self.assertFalse(receipt.gs25_received_at)
        self.assertFalse(receipt.with_user(self.warehouse_user).has_access("read"))
        self.assertFalse(receipt.with_user(self.warehouse_user).has_access("write"))
        with self.assertRaises(AccessError):
            receipt.with_user(self.warehouse_user).action_gs25_start_receiving()
        notifications = self.env["mail.message"].search([
            ("model", "=", "stock.picking"), ("res_id", "=", receipt.id),
            ("subject", "=", "GS25 - Kho tổng đã bàn giao hàng"),
        ])
        self.assertEqual(len(notifications), 1)
        self.assertEqual(notifications.partner_ids, (self.employee | self.manager).partner_id)
        self.assertEqual(notifications.author_id, self.env.ref("base.partner_root"))
        self.assertIn(f"/{receipt.id}", notifications.body)
        self.assertIn(receipt.gs25_proposal_id.name, notifications.body)
        self.assertIn("Samsung SDS", notifications.body)
        receipt._gs25_notify_dispatch(dispatch)
        self.assertEqual(self.env["mail.message"].search_count([
            ("model", "=", "stock.picking"), ("res_id", "=", receipt.id),
            ("subject", "=", "GS25 - Kho tổng đã bàn giao hàng"),
        ]), 1)

    def test_outside_scope_remains_standard_inventory(self):
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.nvt.in_type_id.id,
            "location_id": self.env.ref("stock.stock_location_suppliers").id,
            "location_dest_id": self.nvt.wh_input_stock_loc_id.id,
        })
        self.assertFalse(picking.gs25_receipt_scope)
        self.assertFalse(picking.with_user(self.employee).has_access("read"))
        self.assertFalse(picking.with_user(self.warehouse_user).has_access("read"))
        with self.assertRaises(AccessError):
            picking.with_user(self.employee).action_gs25_start_receiving()
        move = self.env["stock.move"].create({
            "picking_id": picking.id, "product_id": self.product.id, "product_uom_qty": 2,
            "location_id": picking.location_id.id, "location_dest_id": picking.location_dest_id.id,
        })
        picking.action_confirm()
        move.quantity = 2
        move.picked = True
        picking.with_context(skip_sms=True, skip_backorder=True).button_validate()
        self.assertEqual(picking.state, "done")
        copy = picking.copy()
        self.assertFalse(copy.gs25_received_at or copy.gs25_related_receipt_ids)
        self.assertFalse(copy.gs25_receipt_scope)

    def test_two_shipments_same_dx_compare_against_shipped(self):
        proposal = self._proposal(self.product, 30)
        out1, in1, _ = self._chain([(20, None)], proposal=proposal)
        out2, in2, _ = self._chain([(10, None)], proposal=proposal)
        first, second = self._start(in1), self._start(in2)
        self.assertEqual(first.gs25_dispatch_ids, out1)
        self.assertEqual(second.gs25_dispatch_ids, out2)
        for receipt, actual, planned, result in ((first, 20, 20, "matched"), (second, 8, 10, "shortage")):
            line = self._count(receipt, actual)
            receipt.action_gs25_confirm_count()
            self.assertEqual((line.ordered_qty, line.shipped_qty, line.difference_qty, line.result),
                             (30, planned, actual - planned, result))

    def test_begin_and_count_zero_separate_from_reservation(self):
        _, picking, move = self._chain([(10, None)])
        move.quantity = 3
        before = move.quantity
        receipt = self._start(picking)
        line = receipt._gs25_current_count()
        self.assertEqual(receipt.gs25_received_by, self.employee)
        self.assertTrue(receipt.gs25_received_at)
        self.assertFalse(line.is_counted)
        self.assertEqual(line.shipped_qty, 10)
        self.assertEqual(line.counted_qty, 0)
        with self.assertRaises(ValidationError):
            receipt.action_gs25_confirm_count()
        with self.assertRaises(ValidationError):
            self._start(picking)
        self._count(receipt, 0)
        receipt.action_gs25_confirm_count()
        self.assertEqual(line.result, "shortage")
        self.assertEqual(line.counted_by, self.employee)
        self.assertEqual(move.quantity, before)
        self.assertEqual(receipt.gs25_receiving_state, "quality")
        self.assertEqual(len(receipt.gs25_count_line_ids), 1)

    def test_wrong_extra_excess_and_invalid_quantity(self):
        _, picking, move = self._chain([(10, None)])
        receipt = self._start(picking)
        line = self._count(receipt, 12)
        self.assertEqual(line.result, "excess")
        for quantity in (-1, line.uom_id.rounding / 2):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                line.write({"counted_qty": quantity})
        line.write({"actual_product_id": self.other.id, "counted_qty": 5})
        self.assertEqual(line.result, "wrong")
        self.assertEqual(line.receipt_move_id, move)
        self.assertEqual(move.product_id, self.product)
        extra = self.env["gs25.receiving.count.line"].with_user(self.employee).create({
            "picking_id": picking.id, "actual_product_id": self.other.id, "counted_qty": 2, "is_counted": True,
        })
        self.assertEqual(extra.result, "extra")
        with self.assertRaises(AccessError):
            extra.write({"shipped_qty": 1})
        receipt.action_gs25_confirm_count()
        with self.assertRaises(ValidationError):
            line.write({"counted_qty": 1})

    def test_qc_multiple_lots_and_no_inventory_effect(self):
        _, picking, _ = self._chain([(10, self.lots[0]), (15, self.lots[1]), (5, self.lots[2])], product=self.tracked)
        self.lots[2].expiration_date = fields.Datetime.now() - timedelta(days=1)
        quant_domain = [("product_id", "=", self.tracked.id)]
        before = self.env["stock.quant"].search_read(quant_domain, ["location_id", "lot_id", "quantity", "reserved_quantity"])
        receipt = self._start(picking)
        for line in receipt._gs25_current_count():
            line.write({"counted_qty": line.shipped_qty, "is_counted": True})
        receipt.action_gs25_prepare_quality()
        self.assertEqual(receipt.gs25_count_state, "open")
        receipt.action_gs25_confirm_count()
        quality = receipt._gs25_current_quality()
        self.assertEqual(quality.sudo().lot_id, self.lots)
        distributions = [(10, 0), (12, 3), (0, 5)]
        for lot, (accepted, rejected) in zip(self.lots, distributions):
            quality.filtered(lambda line: line.lot_id.id == lot.id).write(self._qc_values(accepted, rejected, "match"))
        receipt.action_gs25_confirm_quality()
        self.assertEqual(set(quality.mapped("result")), {"passed", "partial", "failed"})
        self.assertEqual(sum(quality.mapped("accepted_qty")), 22)
        self.assertEqual(sum(quality.mapped("rejected_qty")), 8)
        self.assertEqual(receipt.gs25_receiving_state, "ready")
        self.assertNotEqual(receipt.state, "done")
        with self.assertRaises(ValidationError):
            picking.button_validate()
        with self.assertRaises(ValidationError):
            picking._action_done()
        self.assertEqual(self.env["stock.quant"].search_read(
            quant_domain, ["location_id", "lot_id", "quantity", "reserved_quantity"],
        ), before)

    def test_qc_missing_wrong_lot_and_expiry(self):
        _, picking, _ = self._chain([(5, self.lots[0])], product=self.tracked)
        receipt = self._start(picking)
        self._count(receipt, 5)
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        quality = receipt._gs25_current_quality()
        for status in ("missing", "wrong"):
            quality.write(dict(self._qc_values(5, lot_check=status), observed_lot="Thông tin chưa khớp"))
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                receipt.action_gs25_confirm_quality()
        quality.write(self._qc_values(5, lot_check="match"))
        self.lots[0].expiration_date = fields.Datetime.now() - timedelta(days=1)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            receipt.action_gs25_confirm_quality()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            quality.write(self._qc_values(5, 1, "match"))
        quality.write(self._qc_values(4, lot_check="match"))
        with self.assertRaises(ValidationError):
            receipt.action_gs25_confirm_quality()

    def test_recount_and_recheck_history(self):
        _, picking, _ = self._chain([(10, None)])
        receipt = self._start(picking)
        original = self._count(receipt)
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        original_qc = receipt._gs25_current_quality()
        original_qc.write(self._qc_values(10))
        receipt.action_gs25_confirm_quality()
        with self.assertRaises(AccessError):
            receipt.action_gs25_request_recount()
        with self.assertRaises(AccessError):
            receipt.action_gs25_request_qc_recheck()
        manager_picking = receipt.with_user(self.manager)
        with self.assertRaises(ValidationError):
            manager_picking._gs25_reopen_receiving("recount", " ")
        manager_picking._gs25_reopen_receiving("quality", "Kiểm lại tem")
        self.assertEqual(receipt.gs25_quality_state, "recheck")
        self.assertTrue(original_qc.checked_at)
        self.assertFalse(original_qc.can_edit)
        receipt.action_gs25_prepare_quality()
        receipt._gs25_current_quality().write(self._qc_values(10))
        receipt.action_gs25_confirm_quality()
        manager_picking._gs25_reopen_receiving("recount", "Đối chiếu bàn giao lần hai")
        current = receipt._gs25_current_count()
        self.assertNotEqual(current, original)
        self.assertEqual(original.counted_qty, 10)
        self.assertTrue(original.counted_at)
        self.assertFalse(current.is_counted)
        self.assertEqual(receipt.gs25_quality_state, "recheck")
        self.assertFalse(receipt._gs25_current_quality())
        self._count(receipt, 9)
        receipt.action_gs25_confirm_count()
        with self.assertRaises(ValidationError):
            receipt.action_gs25_confirm_quality()
        with self.assertRaises(ValidationError):
            original_qc.write({"accepted_qty": 1})

    def test_expiry_configuration_product_over_category(self):
        Policy = self.env["gs25.receiving.expiry.policy"].with_user(self.manager)
        Policy.create({"company_id": self.company.id, "category_id": self.tracked.categ_id.id, "minimum_days": 20})
        self.assertEqual(self.tracked._gs25_receiving_minimum_days(self.company), 20)
        Policy.create({"company_id": self.company.id, "product_id": self.tracked.id, "minimum_days": 0})
        self.assertEqual(self.tracked._gs25_receiving_minimum_days(self.company), 0)
        with self.assertRaises(AccessError):
            Policy.with_user(self.employee).create({"category_id": self.other.categ_id.id, "minimum_days": 7})

    def test_integration_with_replenishment_order(self):
        proposal = self._proposal(self.product, 10)
        route = self.env["stock.route"].search([
            ("supplied_wh_id", "=", self.nvt.id), ("supplier_wh_id", "=", self.dw.id),
        ], limit=1)
        orderpoint = self.env["stock.warehouse.orderpoint"].create({
            "gs25_is_replenishment": True, "product_id": self.product.id, "warehouse_id": self.nvt.id,
            "location_id": self.nvt.lot_stock_id.id, "route_id": route.id,
            "product_min_qty": 1, "product_max_qty": 10, "company_id": self.company.id,
        })
        self.env["stock.quant"]._update_available_quantity(self.product, self.dw.lot_stock_id, 25)
        proposal.line_ids.with_context(gs25_proposal_line_internal=True).write({"orderpoint_id": orderpoint.id})
        proposal._gs25_write_internal({"state": "approved"})
        manager = self.env["res.users"].create({
            "name": "Quản lý RP fixture", "login": "fixture_rc1_rp_manager", "company_id": self.company.id,
            "company_ids": [Command.set(self.company.ids)],
            "group_ids": [Command.link(self.env.ref("gs25_replenishment.group_gs25_replenishment_manager").id)],
        })
        proposal.with_user(manager).action_create_supply_order()
        dispatch = proposal.picking_ids.filtered(lambda picking: picking.picking_type_id == self.dw.out_type_id)
        receipt = proposal.picking_ids.filtered("gs25_receipt_scope")
        self.assertEqual(len(dispatch), 1)
        self.assertEqual(len(receipt), 1)
        with self.assertRaises(ValidationError):
            self._start(receipt)
        dispatch.action_assign()
        self._handover_dispatch(dispatch)
        receipt = self._start(receipt)
        self.assertEqual(receipt.gs25_dispatch_ids, dispatch)
        self.assertEqual(receipt._gs25_current_count().shipped_qty, 10)
        self.assertEqual(receipt._gs25_current_count().source_move_line_id.sudo().move_id.gs25_proposal_id, proposal)

    def test_stock_only_role_and_direct_writes_cannot_forge_receiving(self):
        _, picking, _ = self._chain([(10, None)])
        stock_user = self.env["res.users"].create({
            "name": "Chỉ có quyền Kho fixture", "login": "fixture_rc1_stock_only", "company_id": self.company.id,
            "company_ids": [Command.set(self.company.ids)],
            "group_ids": [Command.link(self.env.ref("stock.group_stock_user").id)],
        })
        with self.assertRaises(AccessError):
            picking.with_user(stock_user).action_gs25_start_receiving()
        with self.assertRaises(AccessError):
            picking.with_user(stock_user).write({"gs25_inventory_completed": True})
        receipt = self._start(picking.with_context(default_is_counted=True, default_counted_qty=9))
        self.assertFalse(receipt._gs25_current_count().is_counted)
        self.assertEqual(receipt._gs25_current_count().counted_qty, 0)
