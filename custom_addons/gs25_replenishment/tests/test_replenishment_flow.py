import base64
import logging
from ast import literal_eval
from datetime import timedelta
from time import perf_counter
from unittest.mock import patch

from lxml import etree
from pytz import timezone

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import formatLang

from odoo.tests.common import new_test_user as mail_new_test_user


# A12. KIỂM THỬ TOÀN BỘ QUY TRÌNH ĐẶT HÀNG BỔ SUNG
@tagged("post_install", "-at_install", "gs25_replenishment")
class TestGS25Replenishment(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Keep the baseline fixture independent of warehouse extensions configured in the test database.
        cls.company = cls.env["res.company"].create({
            "name": "GS25 Replenishment fixture",
            "country_id": cls.env.company.country_id.id,
            "currency_id": cls.env.company.currency_id.id,
        })
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=cls.company.ids,
                                       tracking_disable=True, no_reset_password=True))
        company_values = {"company_id": cls.company.id, "company_ids": [(6, 0, cls.company.ids)]}

        # 1. Kho cửa hàng NVT và kho tổng cung ứng
        cls.warehouse = cls.env["stock.warehouse"].search([
            ("code", "=", "NVT"),
            ("company_id", "=", cls.company.id),
        ], limit=1) or cls.env["stock.warehouse"].create({
            "name": "GS25 Nguyễn Văn Trỗi",
            "code": "NVT",
            "company_id": cls.company.id,
        })
        cls.central_warehouse = cls.env["stock.warehouse"].search([
            ("code", "=", "DW"), ("company_id", "=", cls.company.id),
        ], limit=1) or cls.env["stock.warehouse"].create({
            "name": "Kho tổng GS25", "code": "DW", "company_id": cls.company.id,
        })
        cls.warehouse.write({
            "resupply_wh_ids": [(4, cls.central_warehouse.id)],
            "reception_steps": "two_steps",
        })
        cls.route = cls.env["stock.route"].search([
            ("supplier_wh_id", "=", cls.central_warehouse.id),
            ("supplied_wh_id", "=", cls.warehouse.id),
        ], limit=1)
        assert cls.route, "Thiếu tuyến cung ứng DW – NVT"
        cls.location = cls.warehouse.lot_stock_id
        cls.company.write({
            "gs25_store_warehouse_id": cls.warehouse.id,
            "gs25_central_warehouse_id": cls.central_warehouse.id,
            "gs25_sales_history_days": 7,
            "gs25_lead_days": 1,
            "gs25_coverage_days": 2,
        })

        # 2. Người dùng: nhân viên, quản lý, kho tổng
        cls.staff = mail_new_test_user(
            cls.env, login="gs25_staff", name="Nhân viên GS25",
            groups="gs25_replenishment.group_gs25_replenishment_user",
            tz="Asia/Ho_Chi_Minh",
            **company_values,
        )
        cls.manager = mail_new_test_user(
            cls.env, login="gs25_manager", name="Cửa hàng trưởng GS25",
            groups="gs25_replenishment.group_gs25_replenishment_manager",
            tz="Asia/Ho_Chi_Minh",
            **company_values,
        )
        cls.central = mail_new_test_user(
            cls.env, login="gs25_central", name="Kho tổng GS25",
            groups="gs25_replenishment.group_gs25_replenishment_central",
            tz="Asia/Ho_Chi_Minh",
            **company_values,
        )

        # 3. Sản phẩm quản lý tồn kho
        cls.product_7up = cls.env["product.product"].create({
            "name": "7UP 390ml",
            "default_code": "GS25-7UP",
            "barcode": "8934588012228",
            "type": "consu",
            "is_storable": True,
            "standard_price": 8000,
        })
        cls.product_sw = cls.env["product.product"].create({
            "name": "Sandwich trứng",
            "default_code": "GS25-SW",
            "type": "consu",
            "is_storable": True,
            "tracking": "lot",
            "use_expiration_date": True,
        })
        cls.product_snack = cls.env["product.product"].create({
            "name": "Snack khoai tây",
            "default_code": "GS25-SNACK",
            "type": "consu",
            "is_storable": True,
        })
        cls.lot_sw = cls.env["stock.lot"].create({
            "name": "GS25-SW-001",
            "product_id": cls.product_sw.id,
            "company_id": cls.company.id,
            "expiration_date": fields.Datetime.now() + timedelta(days=30),
        })

        cls.dw_sw_expiration = fields.Datetime.now() + timedelta(days=45)
        cls.lot_dw_sw = cls.env["stock.lot"].create({
            "name": "GS25-SW-DW-001",
            "product_id": cls.product_sw.id,
            "company_id": cls.company.id,
            "expiration_date": cls.dw_sw_expiration,
        })

        Quant = cls.env["stock.quant"]
        Quant._update_available_quantity(cls.product_7up, cls.location, 30)
        Quant._update_available_quantity(
            cls.product_sw, cls.location, 10, lot_id=cls.lot_sw,
        )
        Quant._update_available_quantity(cls.product_snack, cls.location, 50)

        for product in (cls.product_7up, cls.product_snack):
            Quant._update_available_quantity(product, cls.central_warehouse.lot_stock_id, 70)
        Quant._update_available_quantity(cls.product_sw, cls.central_warehouse.lot_stock_id, 70, lot_id=cls.lot_dw_sw)

        # 4. A04. Mức tồn tối thiểu do quản lý thiết lập
        Orderpoint = cls.env["stock.warehouse.orderpoint"].with_user(cls.manager)
        cls.op_7up = Orderpoint.create({
            "gs25_is_replenishment": True,
            "route_id": cls.route.id,
            "product_id": cls.product_7up.id,
            "warehouse_id": cls.warehouse.id,
            "location_id": cls.location.id,
            "product_min_qty": 20,
            "product_max_qty": 40,
            "gs25_pack_qty": 6,
        })
        cls.op_sw = Orderpoint.create({
            "gs25_is_replenishment": True,
            "route_id": cls.route.id,
            "product_id": cls.product_sw.id,
            "warehouse_id": cls.warehouse.id,
            "location_id": cls.location.id,
            "product_min_qty": 8,
            "product_max_qty": 15,
            "gs25_pack_qty": 1,
        })
        cls.op_snack = Orderpoint.create({
            "gs25_is_replenishment": True,
            "route_id": cls.route.id,
            "product_id": cls.product_snack.id,
            "warehouse_id": cls.warehouse.id,
            "location_id": cls.location.id,
            "product_min_qty": 10,
            "product_max_qty": 30,
        })

    # HÀM HỖ TRỢ
    def _local_time(self, days_ago=1):
        tz = timezone("Asia/Ho_Chi_Minh")
        value = fields.Datetime.now() - timedelta(days=days_ago)
        return value.replace(tzinfo=timezone("UTC")).astimezone(tz).strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    def test_dashboard_drilldown_keeps_scope_and_original_report_views(self):
        report = self.env.ref("gs25_replenishment.action_gs25_replenishment_proposal_lines")
        dashboard = self.env["gs25.replenishment.dashboard"].with_user(self.manager)
        payload = dashboard.get_dashboard("overview", "2026-12-01", "2026-12-13")
        scoped = payload["links"][0]
        self.assertEqual(scoped["views"], report.views)
        self.assertFalse({"id", "path", "xml_id"}.intersection(scoped))
        self.assertIn(("company_id", "=", self.company.id), scoped["domain"])
        self.assertIn(("proposal_date", ">=", "2026-11-30 17:00:00"), scoped["domain"])
        self.assertIn(("proposal_date", "<", "2026-12-13 17:00:00"), scoped["domain"])

    def _make_csv(self, rows):
        content = "receipt_ref,line_no,sale_datetime,product_code,quantity\n"
        content += "\n".join(",".join(str(value) for value in row) for row in rows)
        return base64.b64encode(content.encode("utf-8"))

    def _import(self, rows, user=None, file_name="pos.csv", purpose="stock"):
        user = user or self.manager
        record = self.env["gs25.pos.sale.import"].with_user(user).create({
            "file_data": self._make_csv(rows),
            "file_name": file_name,
            "purpose": purpose,
        })
        record.action_check_data()
        return record

    def _adjust_stock(self, product, location, quantity):
        quant = self.env["stock.quant"].with_context(inventory_mode=True).search([
            ("product_id", "=", product.id),
            ("location_id", "=", location.id),
        ])
        self.assertEqual(len(quant), 1)
        target_qty = quant.quantity + quantity
        # D?ng nghi?p v? ki?m k? ?? Odoo t?nh l?i l??ng c?n ??t sau d?ch chuy?n kho.
        quant.inventory_quantity = target_qty
        quant.action_apply_inventory()
        self.assertEqual(quant.quantity, target_qty)

    def _qty(self, product, location=None):
        location = location or self.location
        return product.with_context(location=location.id).qty_available

    def _validate_supply_picking(self, picking, proposal, user, receiving_step=None):
        self.assertEqual(len(picking), 1)
        picking = picking.with_user(user)
        self.assertEqual(picking.gs25_proposal_id, proposal)
        self.assertEqual(picking.origin, proposal.name)
        picking.action_assign()
        self.assertEqual(picking.state, "assigned")

        moves = picking.move_ids
        self.assertEqual(len(moves), len(proposal.line_ids))
        self.assertEqual(moves.gs25_proposal_line_id, proposal.line_ids)
        for move in moves:
            with self.subTest(picking=picking.name, product=move.product_id.display_name):
                proposal_line = move.gs25_proposal_line_id
                self.assertEqual(move.gs25_proposal_id, proposal)
                self.assertEqual(move.product_id, proposal_line.product_id)
                self.assertEqual(move.product_uom_qty, proposal_line.approved_qty)
                self.assertEqual(move.quantity, proposal_line.approved_qty)
                move_lines = move.move_line_ids.filtered(lambda line: line.quantity > 0)
                self.assertEqual(sum(move_lines.mapped("quantity")), proposal_line.approved_qty)
                if move.product_id == self.product_sw:
                    self.assertTrue(all(line.lot_id == self.lot_dw_sw for line in move_lines))
                    self.assertEqual(move_lines.lot_id.expiration_date, self.dw_sw_expiration)
                else:
                    self.assertFalse(move_lines.lot_id)

        if receiving_step:
            receiving_step()
            moves = picking.move_ids
        else:
            if picking in picking._gs25_regular_dispatches():
                picking.action_gs25_receive_dispatch()
                picking.write({
                    "gs25_check_items": True, "gs25_check_lots": True,
                    "gs25_check_packaging": True, "gs25_check_ready": True,
                })
                picking.action_gs25_check_dispatch()
            else:
                moves.picked = True
            picking.with_context(skip_sms=True).button_validate()
        self.assertEqual(picking.state, "done")
        self.assertEqual(set(moves.mapped("state")), {"done"})
        self.assertFalse(picking.backorder_ids)

    def _generate(self, user=None):
        return self.env["gs25.replenishment.proposal"].with_user(
            user or self.staff
        )._gs25_generate_proposal()

    # 1. A01. CẤU HÌNH

    def _adaptive_rule(self):
        self.company.gs25_lead_days = 2
        self.op_7up.write({
            "product_min_qty": 10, "product_max_qty": 40, "gs25_minmax_method": "adaptive",
            "gs25_cycle_days": 3, "gs25_safety_stock": 5, "gs25_safety_stock_set": True,
        })
        return self.op_7up

    def _complete_pos_days(self, number):
        sales = self.env["gs25.pos.sale.import"]
        return patch.object(type(sales), "_gs25_complete_pos_dates", autospec=True,
                            side_effect=lambda model, co, wh, start, end: {
                                start + timedelta(days=i) for i in range(number)
                            })

    def _adaptive_pos(self, amount=140):
        self._adjust_stock(self.product_7up, self.location, amount)
        record = self._import([("ADV-SALE", 1, self._local_time(), "GS25-7UP", amount)])
        record.action_process_stock()
        return record

    def _adaptive_move(self, qty, date, outgoing=False):
        outside = self.env.ref("stock.stock_location_customers" if outgoing else "stock.stock_location_suppliers")
        source, dest = (self.location, outside) if outgoing else (outside, self.location)
        move = self.env["stock.move"].create({
            "company_id": self.company.id, "product_id": self.product_7up.id,
            "product_uom": self.product_7up.uom_id.id, "product_uom_qty": qty,
            "location_id": source.id, "location_dest_id": dest.id,
            "date": date,
        })
        move._action_confirm()
        move.date = date
        return move

    def test_adaptive_01_07_09_16_19_formula_and_fixed(self):
        self.assertEqual(self.op_7up.gs25_minmax_method, "fixed")
        self.assertEqual(self.op_7up._gs25_get_suggested_qty(8), 32)
        op = self._adaptive_rule()
        for source, expected, unmet in [(100, 24, 0), (20, 18, 4), (5, 0, 22)]:
            with self.subTest(mm_adv="07/16/17/18/19", source=source):
                row = op._gs25_adaptive_calculation(8, 5, source, 2)
                self.assertEqual((row["threshold"], row["target"], row["raw"], row["packed"]), (15, 30, 22, 24))
                self.assertEqual(row["quantity"], expected)
                self.assertEqual(row["unmet"], unmet)
                self.assertLessEqual(row["quantity"], source)
                self.assertLessEqual(8 + row["quantity"], 40)
        self.assertEqual(op._gs25_adaptive_calculation(8, 5, 100, 2)["cap"], 30)
        for f, q in [(12, 18), (15, 0), (16, 0), (-1, 36)]:
            self.assertEqual(op._gs25_adaptive_calculation(f, 5, 100, 2)["quantity"], q)
        self.assertEqual(op._gs25_get_suggested_qty(12), 0)
        high = op._gs25_adaptive_calculation(8, 500, 100, 2)
        self.assertEqual((high["threshold"], high["target"], high["quantity"]), (40, 40, 30))
        self.assertIn("max", high["warnings"])
        self.assertEqual(op._gs25_adaptive_calculation(8, 0, 100, 2)["threshold"], 10)

    def test_adaptive_02_06_coverage_sales_and_missing_days(self):
        self._adaptive_rule()
        self._adaptive_pos()
        history = self._import([("ADV-HISTORY", 1, self._local_time(), "GS25-7UP", 28)], purpose="historical")
        history.action_confirm_historical()
        excluded_today = self._import([("ADV-TODAY", 1, self._local_time(days_ago=0), "GS25-7UP", 1)])
        excluded_today.action_process_stock()
        invalid = self._import([("ADV-REFUND", 1, self._local_time(), "GS25-7UP", -2)])
        self.assertEqual(invalid.error_count, 1)
        model = self.env["gs25.pos.sale.import"]
        with self._complete_pos_days(28):
            result = model._gs25_adaptive_sales(self.product_7up | self.product_sw, self.company,
                                               self.warehouse, fields.Datetime.now())
        self.assertEqual(result["complete_days"], 28)
        self.assertEqual(result["totals"].get(self.product_7up.id), 140)
        self.assertEqual(result["totals"].get(self.product_sw.id, 0), 0)
        self._adjust_stock(self.product_7up, self.location, -21)
        with self._complete_pos_days(28):
            line = self._generate().line_ids
        self.assertEqual((line.replenishment_basis["ads"], line.suggested_qty), (5, 24))
        self.assertEqual(line.replenishment_basis["forecast"], 8)
        self.assertEqual(line.replenishment_basis["horizon"], 5)

    def test_adaptive_04_05_safe_fallback_and_configuration(self):
        self._adaptive_rule()
        self._adjust_stock(self.product_7up, self.location, -22)
        Model = self.env["gs25.replenishment.proposal"].with_user(self.staff)
        for evidence in (0, 22, 23):
            with self._complete_pos_days(evidence):
                calc = Model._gs25_get_replenishment_candidates(self.company)[0]["replenishment_basis"]
            self.assertEqual(calc["complete_days"], evidence)
            self.assertEqual(calc["method"], "fixed" if evidence < 23 else "adaptive")
            if evidence < 23:
                self.assertEqual((calc["fallback"], calc["quantity"]), ("coverage", 32))
        self.op_7up.gs25_safety_stock_set = False
        with self._complete_pos_days(28):
            calc = Model._gs25_get_replenishment_candidates(self.company)[0]["replenishment_basis"]
        self.assertEqual((calc["fallback"], calc["quantity"]), ("configuration", 32))

    def test_adaptive_10_12_eta_and_late_overflow(self):
        self._adaptive_rule()
        self._adaptive_pos()
        self._adjust_stock(self.product_7up, self.location, -22)
        now = fields.Datetime.now()
        self._adaptive_move(12, now + timedelta(days=1), outgoing=True)
        self._adaptive_move(10, now + timedelta(days=2))
        self._adaptive_move(4, now - timedelta(days=1))
        self._adaptive_move(40, now + timedelta(days=6))
        self._adaptive_move(50, now + timedelta(days=7), outgoing=True)
        canceled = self._adaptive_move(19, now + timedelta(days=2))
        canceled._action_cancel()
        with self._complete_pos_days(28):
            line = self._generate().line_ids
        calc = line.replenishment_basis
        self.assertEqual((calc["eligible"], calc["incoming"], calc["outgoing"], calc["forecast"]), (8, 10, 12, 6))
        self.assertEqual((calc["overdue_incoming"], calc["late_incoming"], calc["minimum_projected"]), (4, 40, -4))
        self.assertIn("before_eta", calc["warnings"])
        self.assertIn("late_overflow", calc["warnings"])

        # Native stock moves normally have a date. Exercise absent ETA at the forecast boundary.
        Move = self.env["stock.move"]
        unknown = Move.new({"product_id": self.product_7up.id, "date": False})
        Warehouse = type(self.warehouse)
        f = self.warehouse._gs25_qualified_forecast(self.product_7up)
        with patch.object(Warehouse, "_gs25_forecast_boundaries",
                          return_value=(unknown, Move, {self.location.id})), patch.object(
                              Warehouse, "_gs25_eligible_inbound_qty", return_value=2):
            absent = self.warehouse._gs25_adaptive_forecast(
                self.product_7up, f, now, {self.product_7up.id: now + timedelta(days=5)},
            )[self.product_7up.id]
        self.assertEqual((absent["incoming"], absent["unknown_incoming"]), (0, 2))

    def test_adaptive_13_15_quality_and_incoming_transfer(self):
        now = fields.Datetime.now()
        expiry = now + timedelta(days=1)
        self.lot_sw.expiration_date = expiry
        horizons = {self.product_sw.id: now + timedelta(days=5)}
        f = self.warehouse._gs25_qualified_forecast(self.product_sw)
        self.assertEqual(self.warehouse._gs25_adaptive_forecast(self.product_sw, f, now, horizons)
                         [self.product_sw.id]["eligible"], 10)
        self.lot_sw.expiration_date = now - timedelta(days=1)
        f = self.warehouse._gs25_qualified_forecast(self.product_sw)
        self.assertEqual(self.warehouse._gs25_adaptive_forecast(self.product_sw, f, now, horizons)
                         [self.product_sw.id]["eligible"], 0)
        # A completed boundary receipt enters physical stock with no residual incoming.
        now = fields.Datetime.now()
        move = self._adaptive_move(4, now + timedelta(days=1))
        products = self.product_7up
        horizons = {products.id: now + timedelta(days=5)}
        f = self.warehouse._gs25_qualified_forecast(products)
        row = self.warehouse._gs25_adaptive_forecast(products, f, now, horizons)[products.id]
        self.assertEqual((row["eligible"], row["incoming"]), (30, 4))
        move.quantity = 4
        move.picked = True
        move._action_done()
        f = self.warehouse._gs25_qualified_forecast(products)
        row = self.warehouse._gs25_adaptive_forecast(products, f, now, horizons)[products.id]
        self.assertEqual((row["eligible"], row["incoming"]), (34, 0))

    def test_adaptive_20_21_revalidate_approval_and_repeat(self):
        self._adaptive_rule()
        self._adaptive_pos()
        self._adjust_stock(self.product_7up, self.location, -22)
        with self._complete_pos_days(28):
            proposal = self._generate()
            proposal.with_user(self.staff).action_submit()
            proposal.with_user(self.manager).action_approve()
            self.assertEqual(proposal.line_ids.approved_qty, 24)
            self._adjust_stock(self.product_7up, self.location, 6)
            with self.assertRaisesRegex(ValidationError, "duyệt lại"):
                proposal.with_user(self.manager).action_create_supply_order()
            self.assertFalse(proposal.picking_ids)
            self.assertEqual(proposal.line_ids.approved_qty, 24)
            self._adjust_stock(self.product_7up, self.location, -6)
            proposal.with_user(self.manager).action_create_supply_order()
            picks = proposal.picking_ids.ids
            with self.assertRaises(ValidationError):
                proposal.with_user(self.manager).action_create_supply_order()
            self.assertEqual(proposal.picking_ids.ids, picks)

    def test_adaptive_22_23_config_and_fractional_unit(self):
        with self.assertRaises(AccessError):
            self.op_7up.with_user(self.staff).gs25_minmax_method = "adaptive"
        op = self._adaptive_rule()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            op.gs25_cycle_days = -1
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            op.gs25_safety_stock = -1
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            op.write({"gs25_pack_qty": 0.123})
        op.gs25_pack_qty = 0.25
        row = op._gs25_adaptive_calculation(8.125, 5, 1.2, 2)
        self.assertEqual((row["quantity"], row["cap"]), (1.0, 1.0))
        self.assertFalse(op._gs25_is_order_multiple(0.26, 0.25))

    def test_adaptive_24_candidates_50_100(self):
        products = self.env["product.product"]
        Model = self.env["gs25.replenishment.proposal"].with_user(self.staff)
        Rule = self.env["stock.warehouse.orderpoint"].with_user(self.manager)
        original = self.op_7up | self.op_sw | self.op_snack
        original.active = False
        with self._complete_pos_days(28):
            for size in (50, 100):
                batch = products.create([{
                    "name": "ADV-PERF-%s" % i, "type": "consu", "is_storable": True,
                } for i in range(len(products), size)])
                products |= batch
                for product in batch:
                    self.env["stock.quant"]._update_available_quantity(product, self.central_warehouse.lot_stock_id, 20)
                Rule.create([{
                    "gs25_is_replenishment": True, "route_id": self.route.id, "product_id": product.id,
                    "warehouse_id": self.warehouse.id, "location_id": self.location.id,
                    "product_min_qty": 10, "product_max_qty": 40, "gs25_pack_qty": 2,
                    "gs25_minmax_method": "adaptive", "gs25_cycle_days": 3, "gs25_safety_stock_set": True,
                } for product in batch])
                start = perf_counter()
                values = Model._gs25_get_replenishment_candidates(self.company)
                elapsed = perf_counter() - start
                self.assertEqual(len(values), size)
                self.assertTrue(all(item["replenishment_basis"]["method"] == "adaptive" for item in values))
                logging.getLogger(__name__).info("MM-ADV-24 %d SKUs candidate time %.3f s", size, elapsed)

    def test_01_config(self):
        self.assertEqual(self.company._gs25_get_store_warehouse(), self.warehouse)
        self.assertEqual(self.company._gs25_get_store_location(), self.location)
        self.assertEqual(self.company._gs25_get_central_warehouse(), self.central_warehouse)
        self.assertEqual(self.company._gs25_get_central_location(), self.central_warehouse.lot_stock_id)
        self.assertEqual(
            self.company._gs25_check_supply_config(),
            (self.warehouse, self.central_warehouse),
        )
        self.assertIn(self.central_warehouse, self.warehouse.resupply_wh_ids)
        self.assertEqual(self.warehouse.reception_steps, "two_steps")
        self.assertEqual(self.route.supplier_wh_id, self.central_warehouse)
        self.assertEqual(self.route.supplied_wh_id, self.warehouse)
        self.assertEqual(self.warehouse.in_type_id.default_location_dest_id, self.warehouse.wh_input_stock_loc_id)

        with self.assertRaises(ValidationError):
            self.company.gs25_sales_history_days = 0

    # 2. A02-A03. IMPORT BÁN HÀNG VÀ CẬP NHẬT TỒN KHO
    def test_02_import_and_update_stock(self):
        day = self._local_time()
        record = self._import([
            ("HD0001", 1, day, "GS25-7UP", 2),
            ("HD0001", 2, day, "8934588012228", 3),   # tìm theo mã vạch
            ("HD0002", 1, day, "GS25-SW", 4),
        ])

        self.assertEqual(record.state, "checked")
        self.assertEqual(record.valid_count, 3)
        self.assertEqual(record.total_quantity, 9)

        record.action_process_stock()

        self.assertEqual(record.state, "done")
        self.assertEqual(record.picking_id.state, "done")
        self.assertEqual(record.picking_id.location_id, self.location)
        self.assertEqual(self._qty(self.product_7up), 25)
        self.assertEqual(self._qty(self.product_sw), 6)
        self.assertTrue(all(line.is_processed for line in record.line_ids))

    def test_03_prevent_duplicate_sales(self):
        day = self._local_time()
        rows = [("HD0100", 1, day, "GS25-7UP", 1)]
        first = self._import(rows)
        first.action_process_stock()

        # Cùng một file không được import lại
        with self.assertRaises(ValidationError):
            self._import(rows)

        # File khác nhưng chứa dòng đã ghi nhận và dòng trùng trong file
        second = self._import([
            ("HD0100", 1, day, "GS25-7UP", 1),
            ("HD0101", 1, day, "GS25-7UP", 2),
            ("HD0101", 1, day, "GS25-7UP", 2),
        ], file_name="pos2.csv")

        self.assertEqual(second.duplicate_count, 2)
        self.assertEqual(second.valid_count, 1)

        second.action_process_stock()
        self.assertEqual(self._qty(self.product_7up), 27)

        # Không ghi nhận lại phiếu đã hoàn tất
        with self.assertRaises(ValidationError):
            second.action_process_stock()

    def test_04_invalid_sales_rows(self):
        future = (
            fields.Datetime.now() + timedelta(days=3)
        ).strftime("%Y-%m-%d %H:%M:%S")
        record = self._import([
            ("HD0200", 1, self._local_time(), "KHONG-CO", 1),
            ("HD0200", 2, self._local_time(), "GS25-7UP", "abc"),
            ("HD0200", 3, self._local_time(), "GS25-7UP", -1),
            ("HD0200", 4, future, "GS25-7UP", 1),
            ("", 5, self._local_time(), "GS25-7UP", 1),
        ])

        self.assertEqual(record.error_count, 5)

        with self.assertRaises(ValidationError):
            record.action_process_stock()

        # Thiếu cột bắt buộc
        bad = self.env["gs25.pos.sale.import"].with_user(self.manager).create({
            "file_data": base64.b64encode(b"receipt_ref,quantity\nHD1,1"),
            "file_name": "bad.csv",
            "purpose": "stock",
        })
        with self.assertRaises(ValidationError):
            bad.action_check_data()

    def test_05_insufficient_stock(self):
        record = self._import([
            ("HD0300", 1, self._local_time(), "GS25-SW", 50),
        ])

        with self.assertRaises(ValidationError):
            record.action_process_stock()

        self.assertEqual(self._qty(self.product_sw), 10)

    def test_06_import_protection(self):
        record = self._import([
            ("HD0400", 1, self._local_time(), "GS25-7UP", 1),
        ])

        with self.assertRaises(AccessError):
            record.write({"state": "done"})

        with self.assertRaises(AccessError):
            record.line_ids[0].write({"quantity": 100})

        record.action_process_stock()

        with self.assertRaises(AccessError):
            record.unlink()

    def test_w10_pos_historical_and_reporting(self):
        imports = self.env["gs25.pos.sale.import"].with_user(self.manager)
        draft = imports.with_context(default_purpose="stock").create({})
        self.assertFalse(draft.purpose)
        for action in (draft.action_check_data, draft.action_confirm_historical, draft.action_process_stock):
            with self.assertRaisesRegex(ValidationError, "chọn mục đích"):
                action()

        day = self._local_time()
        record = self._import([
            ("W10-REPORT", 1, day, "GS25-7UP", 403),
            ("W10-REPORT", 1, day, "GS25-7UP", 403),
            ("W10-REPORT", 2, day, "INVALID", 1),
        ], purpose="historical")
        pending = self._import([("W10-PENDING", 1, day, "GS25-7UP", 1)], purpose="historical")
        self.assertEqual((record.valid_count, record.duplicate_count, record.error_count), (1, 1, 1))
        with self.assertRaisesRegex(ValidationError, "không được cập nhật tồn kho"):
            record.action_process_stock()
        with self.assertRaises(ValidationError):
            record.write({"purpose": "stock"})

        def stock_snapshot():
            quant_model = self.env["stock.quant"]
            return (
                [self.env[model].search_count([]) for model in (
                    "stock.picking", "stock.move", "stock.move.line", "gs25.replenishment.proposal",
                )],
                quant_model.search([("product_id", "=", self.product_7up.id)], order="id").read(
                    ["quantity", "reserved_quantity", "location_id", "lot_id"]
                ),
            )

        stock_before = stock_snapshot()
        record.action_confirm_historical()
        self.assertEqual(stock_snapshot(), stock_before)
        self.assertEqual(record.state, "historical_done")
        self.assertEqual(record.processed_by_id, self.manager)
        self.assertTrue(record.processed_date)
        self.assertFalse(record.picking_id)
        self.assertFalse(any(record.line_ids.mapped("is_processed")))
        self.assertEqual(record.done_count, 1)
        with self.assertRaises(ValidationError):
            record.action_confirm_historical()
        with self.assertRaises(AccessError):
            record.write({"purpose": "stock"})
        with self.assertRaises(AccessError):
            record.line_ids.filtered("is_historical_confirmed").unlink()

        action = self.env.ref("gs25_replenishment.action_gs25_pos_sale_lines")
        lines = self.env["gs25.pos.sale.line"].with_user(self.manager)
        domain = literal_eval(action.domain) + [("import_id", "in", (record | pending).ids)]
        self.assertEqual(lines.search(domain), record.line_ids.filtered("is_historical_confirmed"))
        self.assertEqual(lines._read_group(domain, ["purpose"], ["quantity:sum"]), [("historical", 403)])

        kg = self.env.ref("uom.product_uom_kgm")
        self.env["product.product"].create({
            "name": "W10 Sản phẩm cân theo kg",
            "default_code": "W10-KG",
            "is_storable": True,
            "uom_id": kg.id,
        })
        mixed = self._import([
            ("W10-MIXED", 1, day, "GS25-7UP", 2),
            ("W10-MIXED", 2, day, "W10-KG", 3.5),
        ], purpose="historical")
        mixed.action_confirm_historical()
        mixed_domain = literal_eval(action.domain) + [("import_id", "=", mixed.id)]
        self.assertEqual(lines._read_group(mixed_domain, ["purpose"], ["quantity:sum"]), [("historical", False)])
        self.assertEqual(
            {unit.id: total for unit, total in lines._read_group(mixed_domain, ["uom_id"], ["quantity:sum"])},
            {self.product_7up.uom_id.id: 2, kg.id: 3.5},
        )
        self.assertIn(kg.name, mixed.quantity_summary)
        self.assertEqual(mixed.total_quantity, 0)

    def test_w10_pos_cross_purpose_duplicate(self):
        for first_purpose, second_purpose in (
            ("historical", "historical"), ("historical", "stock"), ("stock", "historical"),
        ):
            with self.subTest(first=first_purpose, second=second_purpose):
                day = self._local_time()
                reference = f"W10-DUP-{first_purpose}-{second_purpose}"
                first = self._import([(reference, 1, day, "GS25-7UP", 1)], purpose=first_purpose)
                second = self._import([(reference, 1, day, "GS25-7UP", 2)], purpose=second_purpose)
                actions = {"stock": "action_process_stock", "historical": "action_confirm_historical"}
                getattr(first, actions[first_purpose])()
                qty = self._qty(self.product_7up)
                with self.assertRaisesRegex(ValidationError, "Không có dòng"):
                    getattr(second, actions[second_purpose])()
                self.assertEqual(second.state, "checked")
                self.assertFalse(second.picking_id)
                self.assertEqual(self._qty(self.product_7up), qty)
                second.action_check_data()
                self.assertEqual(second.duplicate_count, 1)

    def test_w10_pos_permissions(self):
        record = self._import([
            ("W10-RIGHT", 1, self._local_time(), "GS25-7UP", 1),
        ], purpose="historical")
        employee_record = record.with_user(self.staff)
        with self.assertRaises(AccessError):
            employee_record.read(["purpose"])
        for action in (
            employee_record.action_check_data, employee_record.action_confirm_historical,
            employee_record.action_process_stock,
        ):
            with self.assertRaises(AccessError):
                action()
        with self.assertRaises(AccessError):
            record.with_user(self.central).read(["purpose"])

    # 3. A04. MỨC TỒN TỐI THIỂU
    def test_07_min_level(self):
        # Luôn ở chế độ thủ công để Odoo không tự tạo đơn mua
        self.assertEqual(self.op_7up.trigger, "manual")
        self.op_7up.with_user(self.manager).write({"trigger": "auto"})
        self.assertEqual(self.op_7up.trigger, "manual")

        with self.assertRaises(AccessError):
            self.op_7up.with_user(self.staff).write({"product_min_qty": 5})

        with self.assertRaises(ValidationError):
            self.op_7up.with_user(self.manager).write({"gs25_pack_qty": 0})

        with self.assertRaises(ValidationError):
            self.op_7up.with_user(self.manager).write({
                "product_min_qty": 50,
                "product_max_qty": 10,
            })

        action = self.env["stock.warehouse.orderpoint"].with_user(
            self.manager
        ).action_gs25_open_min_levels()
        self.assertEqual(
            action["context"]["default_location_id"], self.location.id,
        )

    # 4. A06. MIN – MAX CHUẨN ODOO
    def test_08_suggested_qty_formula(self):
        self.assertEqual(self.op_7up._gs25_get_suggested_qty(), 0)
        self._adjust_stock(self.product_7up, self.location, -15)
        self.assertEqual(self.op_7up.qty_forecast, 15)
        self.assertEqual(self.op_7up._gs25_get_suggested_qty(), 25)

    def test_w10_core_demand_dw_capacity_and_cancelled_forecast(self):
        self._adjust_stock(self.product_7up, self.location, -22)
        warehouse = self.central_warehouse
        quant = self.env["stock.quant"].search([
            ("location_id", "=", warehouse.lot_stock_id.id), ("product_id", "=", self.product_7up.id),
        ])
        quant.inventory_quantity = 25
        quant.action_apply_inventory()
        proposal = self._generate()
        line = proposal.line_ids
        self.assertEqual((line.forecast_qty, line.suggested_qty, line.source_available_qty, line.source_shortage_qty),
                         (8, 32, 25, 7))
        self.assertEqual(self.warehouse._gs25_qualified_forecast(self.product_7up)[self.product_7up.id]["incoming"], 0)
        self.assertFalse(self._generate())
        proposal.with_user(self.staff).action_submit()
        proposal.with_user(self.manager).action_approve()
        with self.assertRaisesRegex(ValidationError, "Kho tổng không đủ"):
            proposal.with_user(self.manager).action_create_supply_order()
        self.assertFalse(proposal.picking_ids)

        move = self.env["stock.move"].create({
            "company_id": self.company.id, "product_id": self.product_7up.id,
            "product_uom": self.product_7up.uom_id.id,
            "product_uom_qty": 4, "location_id": self.env.ref("stock.stock_location_suppliers").id,
            "location_dest_id": self.location.id,
        })
        move._action_confirm()
        self.assertEqual(self.warehouse._gs25_qualified_forecast(self.product_7up)[self.product_7up.id]["forecast"], 12)
        move._action_cancel()
        self.assertEqual(self.warehouse._gs25_qualified_forecast(self.product_7up)[self.product_7up.id]["forecast"], 8)

    # 5. A05-A11. TOÀN BỘ QUY TRÌNH
    def test_09_full_replenishment_flow(self):
        # Bán hàng làm 7UP và Sandwich xuống dưới mức tối thiểu
        record = self._import([
            ("HD0500", 1, self._local_time(1), "GS25-7UP", 8),
            ("HD0501", 1, self._local_time(2), "GS25-7UP", 6),
            ("HD0502", 1, self._local_time(1), "GS25-SW", 3),
        ])
        record.action_process_stock()
        self.assertEqual(self._qty(self.product_7up), 16)
        self.assertEqual(self._qty(self.product_sw), 7)

        # A05-A07. Nhân viên kiểm tra tồn và lập đề xuất
        proposal = self._generate()
        self.assertTrue(proposal)
        self.assertEqual(proposal.state, "draft")
        self.assertEqual(
            set(proposal.line_ids.product_id.ids),
            {self.product_7up.id, self.product_sw.id},
        )

        line_7up = proposal.line_ids.filtered(
            lambda line: line.product_id == self.product_7up
        )
        # Min – Max: tồn dự báo 16, mục tiêu 40, cần bổ sung 24.
        self.assertAlmostEqual(line_7up.avg_daily_sales, 2.0)
        self.assertEqual(line_7up.forecast_qty, 16)
        self.assertEqual(line_7up.suggested_qty, 24)

        # Sản phẩm đang có đề xuất chưa xử lý không bị đề xuất lặp
        self.assertFalse(self._generate())

        # Nhân viên không được duyệt hoặc đổi trạng thái
        with self.assertRaises(AccessError):
            proposal.with_user(self.staff).write({"state": "approved"})

        proposal.with_user(self.staff).action_submit()
        self.assertEqual(proposal.state, "waiting")

        with self.assertRaises(AccessError):
            proposal.with_user(self.staff).action_approve()

        with self.assertRaises(AccessError):
            line_7up.with_user(self.staff).write({"approved_qty": 12})

        # A08. Quản lý điều chỉnh số lượng: bắt buộc nhập lý do
        line_7up.with_user(self.manager).write({"approved_qty": 30})
        self.assertTrue(line_7up.is_adjusted)

        with self.assertRaises(ValidationError):
            proposal.with_user(self.manager).action_approve()

        line_7up.with_user(self.manager).write({
            "adjust_reason": "Sắp có chương trình khuyến mãi",
        })

        # A09. Quản lý duyệt
        proposal.with_user(self.manager).action_approve()
        self.assertEqual(proposal.state, "approved")
        self.assertEqual(proposal.approved_by_id, self.manager)

        with self.assertRaises(AccessError):
            line_7up.with_user(self.manager).write({"approved_qty": 6})

        # A10-A11. Tạo chứng từ cung ứng liên kho
        proposal.with_user(self.manager).action_create_supply_order()
        self.assertEqual(proposal.state, "ordered")
        with self.assertRaises(ValidationError):
            proposal.with_user(self.manager).action_create_supply_order()
        self.assertFalse(self._generate())

        dw_stock = self.central_warehouse.lot_stock_id
        nvt_input = self.warehouse.wh_input_stock_loc_id
        lot_stock = self.location

        def assert_stock(up_qty, sandwich_qty):
            for product, expected in ((self.product_7up, up_qty), (self.product_sw, sandwich_qty)):
                with self.subTest(product=product.display_name):
                    self.assertEqual(
                        tuple(self._qty(product, location) for location in (dw_stock, nvt_input, lot_stock)),
                        expected,
                    )

        self.assertEqual(line_7up.approved_qty, 30)
        self.assertEqual(
            proposal.line_ids.filtered(lambda line: line.product_id == self.product_sw).approved_qty, 8,
        )
        delivery = proposal.picking_ids.filtered(
            lambda picking: picking.picking_type_id == self.central_warehouse.out_type_id
        )
        receipt = proposal.picking_ids.filtered(lambda picking: picking.picking_type_id == self.warehouse.in_type_id)
        self.assertEqual(len(delivery), 1)
        self.assertEqual(delivery.location_id, dw_stock)
        self.assertEqual(len(receipt), 1)
        self.assertEqual(receipt.location_dest_id, nvt_input)
        self.assertEqual(receipt.state, "waiting")
        assert_stock((70, 0, 16), (70, 0, 7))

        def assert_forecast(physical, incoming, forecast):
            row = self.warehouse._gs25_qualified_forecast(self.product_7up)[self.product_7up.id]
            self.assertEqual((row["physical"], row["incoming"], row["forecast"]), (physical, incoming, forecast))

        assert_forecast(16, 30, 46)
        self._validate_supply_picking(delivery, proposal, self.central)
        assert_stock((40, 0, 16), (62, 0, 7))
        assert_forecast(16, 30, 46)

        managed = "gs25_receipt_scope" in receipt._fields and receipt.gs25_receipt_scope
        if managed:
            self.staff.group_ids = [(4, self.env.ref("gs25_receiving.group_receiving_user").id)]
            receipt = receipt.with_user(self.staff)
            action = receipt.action_gs25_start_receiving()
            self.env[action["res_model"]].with_user(self.staff).with_context(**action["context"]).create({
                "handover": "Đối chiếu chứng từ RP-09",
            }).action_confirm()
            for count in receipt._gs25_current_count():
                count.write({"counted_qty": count.shipped_qty, "is_counted": True})
            receipt.action_gs25_confirm_count()
            receipt.action_gs25_prepare_quality()
            for qc in receipt._gs25_current_quality():
                qc.write({"accepted_qty": qc.counted_qty, "packaging": "ok", "seal": "na",
                          "condition": "ok", "storage": "na",
                          "lot_check": "match" if qc.count_line_id.source_lot_id else "na"})
            receipt.action_gs25_confirm_quality()
        self._validate_supply_picking(receipt, proposal, self.staff,
                                      receipt.action_gs25_finalize_receipt if managed else None)
        assert_stock((40, 30, 16), (62, 8, 7))
        assert_forecast(16, 30, 46)

        storage = proposal.picking_ids.filtered(
            lambda picking: picking.location_id == nvt_input and picking.location_dest_id == lot_stock
        )
        self.assertEqual(storage.picking_type_id.sequence_code, "STOR")
        self._validate_supply_picking(storage, proposal, self.staff,
                                      receipt.action_gs25_store_accepted if managed else None)
        assert_stock((40, 0, 46), (62, 0, 15))
        assert_forecast(46, 0, 46)
        self.assertEqual(proposal.picking_ids, delivery | receipt | storage)
        self.assertEqual(proposal.state, "ordered")
        received_quants = self.env["stock.quant"].search([
            ("lot_id", "=", self.lot_dw_sw.id),
            ("location_id", "=", lot_stock.id),
        ])
        self.assertEqual(sum(received_quants.mapped("quantity")), 8)

    def test_10_reject_proposal(self):
        self._adjust_stock(self.product_snack, self.location, -45)
        proposal = self._generate()
        proposal.with_user(self.staff).action_submit()

        wizard = self.env["gs25.replenishment.reject.wizard"].with_user(
            self.manager
        ).create({
            "proposal_id": proposal.id,
            "reject_reason": "Tạm ngưng bán sản phẩm",
        })
        wizard.action_confirm_reject()

        self.assertEqual(proposal.state, "rejected")
        self.assertEqual(proposal.rejected_by_id, self.manager)

        with self.assertRaises(ValidationError):
            proposal.with_user(self.manager).action_approve()

        # Sau khi từ chối, lần kiểm tra sau được đề xuất lại
        self.assertTrue(self._generate())

    def _approved_supply(self):
        self._adjust_stock(self.product_snack, self.location, -45)
        proposal = self._generate()
        proposal.with_user(self.staff).action_submit()
        proposal.with_user(self.manager).action_approve()
        return proposal

    def test_11_central_insufficient_stock(self):
        proposal = self._approved_supply()
        self._adjust_stock(self.product_snack, self.central_warehouse.lot_stock_id, -65)
        with self.assertRaises(ValidationError):
            proposal.with_user(self.manager).action_create_supply_order()
        self.assertEqual(proposal.state, "approved")
        self.assertFalse(proposal.picking_ids)

    def test_12_supply_permission(self):
        proposal = self._approved_supply()
        with self.assertRaises(AccessError):
            proposal.with_user(self.staff).action_create_supply_order()
        self.assertFalse(proposal.picking_ids)

    def test_rc7_proposal_report_and_scheduler_scope(self):
        Warehouse = self.env["stock.warehouse"]
        other = Warehouse.create({"name": "Kho ngoài phạm vi RC7", "code": "RC7X", "company_id": self.company.id})
        proposals = self.env["gs25.replenishment.proposal"].with_context(gs25_proposal_internal=True)
        local, foreign = proposals.create([
            {"warehouse_id": warehouse.id, "line_ids": [(0, 0, {
                "product_id": self.product_7up.id, "suggested_qty": 2, "approved_qty": 2,
            })]} for warehouse in (self.warehouse, other)
        ])
        records = [("id", "in", (local | foreign).ids)]
        lines = local.line_ids | foreign.line_ids
        self.assertEqual(proposals.with_user(self.staff).search(records), local)
        self.assertFalse(proposals.with_user(self.central).search(records))
        (local | foreign)._gs25_write_internal({"state": "ordered"})
        self.assertEqual(proposals.with_user(self.central).search(records), local)
        self.assertEqual(lines.with_user(self.central).search([("id", "in", lines.ids)]), local.line_ids)
        self.assertFalse(foreign.with_user(self.manager).has_access("read"))
        with self.assertRaises(AccessError):
            local.line_ids.with_user(self.central).write({"approved_qty": 99})
        scheduler_menu = self.env.ref("stock.menu_procurement_compute")
        self.assertNotIn(scheduler_menu.id, scheduler_menu.with_user(self.staff)._visible_menu_ids())
        action = self.env.ref("stock.ir_cron_scheduler_action_ir_actions_server")
        with self.assertRaises(AccessError):
            action.with_user(self.staff).run()
        with self.assertRaises(AccessError):
            self.env["stock.rule"].with_user(self.staff).run_scheduler()

    def test_15_staff_cannot_import(self):
        with self.assertRaises(AccessError):
            self._import([
                ("HD0700", 1, self._local_time(), "GS25-7UP", 1),
            ], user=self.staff)

    def test_13_cron_generate(self):
        self._adjust_stock(self.product_snack, self.location, -45)
        self.env["gs25.replenishment.proposal"]._gs25_cron_generate_proposals()
        proposal = self.env["gs25.replenishment.proposal"].search([
            ("source", "=", "cron"),
            ("company_id", "=", self.company.id),
        ])
        self.assertEqual(len(proposal), 1)
        self.assertEqual(proposal.line_ids.product_id, self.product_snack)

        # Người dùng không tự tạo phiếu đề xuất thủ công
        with self.assertRaises(AccessError):
            self.env["gs25.replenishment.proposal"].with_user(self.staff).create({
                "warehouse_id": self.warehouse.id,
            })

    def test_14_refresh_and_remove_line(self):
        record = self._import([
            ("HD0600", 1, self._local_time(1), "GS25-7UP", 15),
        ])
        record.action_process_stock()
        self._adjust_stock(self.product_snack, self.location, -45)
        proposal = self._generate()
        self.assertEqual(len(proposal.line_ids), 2)

        # Nhân viên bỏ sản phẩm không cần đặt khỏi phiếu Nháp
        snack_line = proposal.line_ids.filtered(
            lambda line: line.product_id == self.product_snack
        )
        proposal.with_user(self.staff).write({
            "line_ids": [(2, snack_line.id)],
        })
        self.assertEqual(len(proposal.line_ids), 1)

        # Tồn 7UP được bổ sung đủ: cập nhật số liệu sẽ bỏ dòng 7UP
        self._adjust_stock(self.product_7up, self.location, 30)
        proposal.with_user(self.staff).action_refresh_lines()
        self.assertFalse(proposal.line_ids)

        with self.assertRaises(ValidationError):
            proposal.with_user(self.staff).action_submit()

    def _numbering_draft(self, user=None):
        return self.env["gs25.replenishment.proposal"].with_context(
            gs25_proposal_internal=True,
        ).create({
            "warehouse_id": self.warehouse.id,
            "requested_by_id": (user or self.staff).id,
        })

    def _dx_sequence(self):
        return self.env.ref("gs25_replenishment.seq_gs25_replenishment_proposal")

    def _dx_next_number(self):
        sequence = self._dx_sequence()
        sequence.invalidate_recordset(["number_next_actual"])
        return sequence.number_next_actual

    def test_16_manual_draft_numbering_and_search(self):
        next_number = self._dx_next_number()
        self._adjust_stock(self.product_snack, self.location, -45)
        Proposal = self.env["gs25.replenishment.proposal"].with_user(self.staff)
        action = Proposal.action_gs25_generate_proposal()
        proposal = Proposal.browse(action["res_id"])
        other_draft = self._numbering_draft()
        self.assertFalse(proposal.name)
        self.assertFalse(other_draft.name)
        self.assertEqual(self._dx_next_number(), next_number)
        label = f"Phiếu chưa cấp mã #{proposal.id}"
        self.assertEqual(proposal.display_name, label)
        self.assertIn(proposal, Proposal.search([("display_name", "ilike", label)]))
        self.assertIn(proposal, Proposal.search([("display_name", "in", [label])]))
        self.assertNotIn(other_draft, Proposal.search([("display_name", "=", label)]))
        self.assertNotIn(proposal, Proposal.search([("display_name", "not ilike", label)]))
        self.assertIn((proposal.id, label), Proposal.name_search(f"#{proposal.id}"))
        self.assertEqual(proposal.line_ids.proposal_id.display_name, label)

        with self.assertRaises(AccessError):
            proposal.with_context(gs25_proposal_internal=True).write({"name": "DX-FAKE"})
        with self.assertRaises(AccessError):
            proposal.write({"submitted_date": fields.Datetime.now()})
        with self.assertRaises(AccessError):
            Proposal.with_context(gs25_proposal_internal=True).create({
                "warehouse_id": self.warehouse.id, "name": "DX-FAKE",
            })
        proposal.action_submit()
        expected_name = f"DX-{next_number:03d}"
        self.assertEqual(proposal.name, expected_name)
        self.assertEqual(proposal.display_name, expected_name)
        self.assertTrue(proposal.submitted_date)
        self.assertEqual(self._dx_next_number(), next_number + 1)
        self.assertEqual(Proposal.search([("display_name", "=", expected_name)]), proposal)

    def test_17_invalid_and_repeated_submission(self):
        next_number = self._dx_next_number()
        self._adjust_stock(self.product_snack, self.location, -45)
        proposal = self._generate()
        empty = self._numbering_draft()

        with self.assertRaises(ValidationError):
            (proposal | empty).with_user(self.staff).action_submit()
        with self.assertRaises(ValidationError):
            empty.with_user(self.staff).action_submit()
        self.assertEqual(proposal.state, "draft")
        self.assertFalse(proposal.name)
        self.assertFalse(empty.name)
        self.assertEqual(self._dx_next_number(), next_number)

        proposal.action_submit()
        first_submission = proposal.submitted_date
        name = proposal.name
        with self.assertRaises(ValidationError):
            proposal.action_submit()
        self.assertEqual(self._dx_next_number(), next_number + 1)
        self.assertEqual(proposal.submitted_date, first_submission)
        self.assertEqual(proposal.name, name)

    def test_18_draft_deletion_permissions_and_batches(self):
        own = self._numbering_draft()
        other = self._numbering_draft(self.manager)
        next_number = self._dx_next_number()
        self.assertTrue(own.with_user(self.staff).can_delete_draft)
        self.assertFalse(other.with_user(self.staff).can_delete_draft)
        self.assertTrue(own.with_user(self.manager).can_delete_draft)
        with self.assertRaises(AccessError):
            other.with_user(self.staff).action_delete_draft()
        with self.assertRaises(AccessError):
            (own | other).with_user(self.staff).unlink()
        self.assertEqual((own | other).exists(), own | other)
        with self.assertRaises(AccessError):
            own.with_user(self.central).unlink()
        action = own.with_user(self.staff).action_delete_draft()
        self.assertEqual(action["res_model"], own._name)
        self.assertFalse(own.exists())

        own = self._numbering_draft()
        (own | other).with_user(self.manager).unlink()
        self.assertFalse((own | other).exists())
        self.assertEqual(self._dx_next_number(), next_number)

    def test_19_preserve_submission_history_and_legacy_codes(self):
        sequence = self._dx_sequence()
        legacy_draft = self._numbering_draft()
        legacy_draft._gs25_write_internal({"name": sequence.next_by_id()})
        next_number = self._dx_next_number()
        self.assertTrue(legacy_draft.with_user(self.staff).can_delete_draft)
        legacy_draft.with_user(self.staff).unlink()
        self.assertEqual(self._dx_next_number(), next_number)

        self._adjust_stock(self.product_snack, self.location, -45)
        proposal = self._generate()
        legacy_name = sequence.next_by_id()
        proposal._gs25_write_internal({"name": legacy_name})
        next_number = self._dx_next_number()
        proposal.action_submit()
        first_submission = proposal.submitted_date
        self.assertEqual(proposal.name, legacy_name)
        self.assertEqual(self._dx_next_number(), next_number)
        with self.assertRaises(AccessError):
            proposal.with_user(self.manager).unlink()

        # Mô phỏng dữ liệu hợp lệ nếu phiếu được trả bổ sung trong đợt sau.
        proposal._gs25_write_internal({"state": "draft"})
        self.assertFalse(proposal.can_delete_draft)
        with self.assertRaises(AccessError):
            proposal.unlink()
        proposal.action_submit()
        self.assertEqual(proposal.submitted_date, first_submission)
        self.assertEqual(proposal.name, legacy_name)
        self.assertEqual(self._dx_next_number(), next_number)

        for state in ("approved", "ordered", "rejected"):
            proposal._gs25_write_internal({"state": state})
            self.assertFalse(proposal.with_user(self.manager).can_delete_draft)
            with self.assertRaises(AccessError):
                proposal.with_user(self.manager).unlink()

        fresh_draft = self._numbering_draft().with_user(self.staff)
        with self.assertRaises(AccessError):
            fresh_draft.action_cancel()
        self.assertFalse(fresh_draft.name)
        self.assertEqual(self._dx_next_number(), next_number)
        self.assertTrue(fresh_draft.can_delete_draft)

    def test_20_draft_with_supply_document_cannot_be_deleted(self):
        with_picking = self._numbering_draft()
        self.env["stock.picking"].create({
            "picking_type_id": self.central_warehouse.out_type_id.id,
            "location_id": self.central_warehouse.lot_stock_id.id,
            "location_dest_id": self.location.id,
            "gs25_proposal_id": with_picking.id,
        })
        direct_move = self._numbering_draft()
        self._adjust_stock(self.product_snack, self.location, -45)
        line_move = self._generate()
        move_values = {
            "product_id": self.product_snack.id,
            "product_uom_qty": 1,
            "location_id": self.central_warehouse.lot_stock_id.id,
            "location_dest_id": self.location.id,
        }
        self.env["stock.move"].create([
            dict(move_values, gs25_proposal_id=direct_move.id),
            dict(move_values, gs25_proposal_line_id=line_move.line_ids.id),
        ])
        self.assertFalse(line_move.picking_ids)
        self.assertFalse(line_move.move_ids)
        for proposal in with_picking | direct_move | line_move:
            for user in (self.staff, self.manager):
                candidate = proposal.with_user(user)
                self.assertFalse(candidate.can_delete_draft)
                with self.assertRaises(AccessError):
                    candidate.unlink()

    def test_21_cron_draft_notification_and_submit_notification(self):
        next_number = self._dx_next_number()
        outside_company = self.env["res.company"].create({
            "name": "GS25 - Công ty ngoài phạm vi", "gs25_auto_check": False,
        })
        outside_manager = mail_new_test_user(
            self.env, login="gs25_outside_manager",
            groups="gs25_replenishment.group_gs25_replenishment_manager",
            company_id=outside_company.id, company_ids=[(6, 0, outside_company.ids)],
        )
        self._adjust_stock(self.product_snack, self.location, -45)
        self.env["gs25.replenishment.proposal"]._gs25_cron_generate_proposals()
        proposal = self.env["gs25.replenishment.proposal"].search([
            ("source", "=", "cron"), ("state", "=", "draft"),
            ("company_id", "=", self.company.id),
        ])
        self.assertEqual(len(proposal), 1)
        self.assertFalse(proposal.name)
        self.assertEqual(self._dx_next_number(), next_number)
        Message = self.env["mail.message"]
        messages = Message.search([
            ("model", "=", proposal._name), ("res_id", "=", proposal.id),
            ("message_type", "=", "user_notification"),
        ])
        self.assertEqual(len(messages), 1)
        self.assertIn(proposal.display_name, messages.body)
        self.assertIn(f"Đã lập {proposal.display_name}", messages.body)
        self.assertNotIn("Phiếu Phiếu", messages.body)
        self.assertNotIn(f"DX-{next_number:03d}", messages.body)
        link = f"/web#id={proposal.id}&amp;model={proposal._name}&amp;view_type=form"
        self.assertIn(link, messages.body)
        self.assertEqual(messages.author_id, self.env.ref("base.partner_root"))
        eligible = self.env.ref(
            "gs25_replenishment.group_gs25_replenishment_manager"
        ).all_user_ids.filtered(
            lambda user: user.active and not user.share and self.company in user.company_ids
        )
        self.assertEqual(messages.partner_ids, eligible.partner_id)
        self.assertIn(self.manager.partner_id, messages.partner_ids)
        forbidden = (self.staff | self.central | outside_manager).partner_id
        self.assertFalse(forbidden & messages.partner_ids)
        with self.assertRaises(AccessError):
            proposal.with_user(outside_manager).unlink()

        proposal.with_user(self.manager).action_submit()
        sent = Message.search([
            ("model", "=", proposal._name), ("res_id", "=", proposal.id),
            ("message_type", "=", "user_notification"), ("id", "!=", messages.id),
        ])
        self.assertEqual(len(sent), 1)
        self.assertIn(proposal.name, sent.subject)
        self.assertIn(proposal.name, sent.body)
        self.assertIn(link, sent.body)
        self.assertEqual(sent.partner_ids, eligible.partner_id)

    def test_22_draft_actions_and_label_in_views(self):
        Proposal = self.env["gs25.replenishment.proposal"].with_user(self.staff)
        prefix = "gs25_replenishment.view_gs25_replenishment_proposal_"

        def get_arch(view_type):
            view_id = self.env.ref(prefix + view_type).id
            return etree.fromstring(Proposal.get_view(view_id, view_type)["arch"])

        form = get_arch("form")
        self.assertEqual(form.get("delete"), "false")
        self.assertEqual(get_arch("list").get("delete"), "false")
        self.assertEqual(
            form.xpath("string(./header/button[@name='action_delete_draft']/@invisible)"),
            "not can_delete_draft",
        )
        self.assertEqual(
            form.xpath("string(./header/button[@name='action_cancel']/@invisible)"),
            "not can_cancel",
        )
        for arch in (form, get_arch("list"), get_arch("search")):
            self.assertTrue(arch.xpath(".//field[@name='display_name']"))

    def _lifecycle_waiting(self, user=None):
        self._adjust_stock(self.product_snack, self.location, -45)
        proposal = self._generate(user)
        self.assertTrue(proposal)
        proposal.action_submit()
        return proposal

    def _lifecycle_wizard(self, proposal, user, operation, reason):
        record = proposal.with_user(user)
        action = record.action_open_return_wizard() if operation == "return" else record.action_cancel()
        return self.env[action["res_model"]].with_user(user).with_context(
            **action["context"],
        ).create({"reason": reason})

    def _return_for_update(self, proposal, reason="Kiểm tra lại số liệu"):
        return self._lifecycle_wizard(proposal, self.manager, "return", reason).action_confirm()

    def _cancel_proposal(self, proposal, user, reason="Nhu cầu đã thay đổi"):
        return self._lifecycle_wizard(proposal, user, "cancel", reason).action_confirm()

    def _proposal_messages(self, proposal, message_type):
        return self.env["mail.message"].search([
            ("model", "=", proposal._name),
            ("res_id", "=", proposal.id),
            ("message_type", "=", message_type),
        ], order="id")

    def test_rp_1b_01_manager_returns_waiting(self):
        proposal = self._lifecycle_waiting()
        code = proposal.name
        wizard = self._lifecycle_wizard(proposal, self.manager, "return", " Bổ sung số liệu ")
        self.assertEqual(wizard.operation, "return")
        self.assertEqual(wizard.action_confirm()["type"], "ir.actions.act_window_close")
        self.assertEqual(proposal.state, "draft")
        self.assertEqual(proposal.returned_by_id, self.manager)
        self.assertTrue(proposal.returned_date)
        self.assertEqual(proposal.return_reason, "Bổ sung số liệu")
        self.assertEqual(proposal.name, code)
        self.assertFalse(proposal.picking_ids)
        self.assertFalse(proposal.move_ids)
        with self.assertRaises(ValidationError):
            wizard.action_confirm()

    def test_rp_1b_02_employee_cannot_return(self):
        proposal = self._lifecycle_waiting()
        with self.assertRaises(AccessError):
            proposal.action_open_return_wizard()
        wizard = self.env["gs25.replenishment.lifecycle.wizard"].with_user(self.staff).create({
            "proposal_id": proposal.id, "operation": "return", "reason": "Không có quyền",
        })
        with self.assertRaises(AccessError):
            wizard.action_confirm()
        self.assertEqual(proposal.state, "waiting")

    def test_rp_1b_03_return_requires_reason(self):
        proposal = self._lifecycle_waiting()
        for reason in (False, "  \n\t"):
            with self.subTest(reason=reason), self.assertRaises(ValidationError):
                proposal.with_user(self.manager)._gs25_return_for_update(reason)
        wizard = self._lifecycle_wizard(proposal, self.manager, "return", "  ")
        with self.assertRaises(ValidationError):
            wizard.action_confirm()
        self.assertEqual(proposal.state, "waiting")
        self.assertFalse(proposal.returned_date)

    def test_rp_1b_04_owner_edits_returned_draft(self):
        proposal = self._lifecycle_waiting()
        self._return_for_update(proposal)
        proposal.write({"note": "Đã đối chiếu tồn thực tế"})
        self._adjust_stock(self.product_snack, self.location, 1)
        proposal.action_refresh_lines()
        self.assertEqual(proposal.line_ids.suggested_qty, 24)
        self.assertEqual(proposal.note, "Đã đối chiếu tồn thực tế")
        proposal.line_ids.unlink()
        self.assertFalse(proposal.line_ids)
        with self.assertRaises(ValidationError):
            proposal.action_submit()

    def test_rp_1b_05_resubmits_returned_draft(self):
        proposal = self._lifecycle_waiting()
        self._return_for_update(proposal)
        proposal.action_submit()
        self.assertEqual(proposal.state, "waiting")
        self.assertTrue(proposal.resubmitted_date)
        with self.assertRaises(ValidationError):
            proposal.action_submit()

    def test_rp_1b_06_resubmit_preserves_sequence_and_first_send(self):
        proposal = self._lifecycle_waiting()
        code, first_send = proposal.name, proposal.submitted_date
        next_number = self._dx_next_number()
        self._return_for_update(proposal)
        proposal.action_submit()
        self.assertEqual((proposal.name, proposal.submitted_date), (code, first_send))
        self.assertEqual(self._dx_next_number(), next_number)
        with self.assertRaises(AccessError):
            proposal.with_user(self.manager).write({"resubmitted_date": first_send})

    def test_rp_1b_07_resubmission_requires_new_approval(self):
        proposal = self._lifecycle_waiting()
        self._return_for_update(proposal)
        proposal.action_submit()
        review = proposal.with_user(self.manager)
        self.assertFalse(review.approved_by_id)
        self.assertFalse(review.approved_date)
        self.assertFalse(review.can_order)
        with self.assertRaises(ValidationError):
            review.action_create_supply_order()
        review.action_approve()
        self.assertEqual(review.state, "approved")
        self.assertEqual(review.approved_by_id, self.manager)
        self.assertTrue(review.can_order)

    def test_rp_1b_08_returned_draft_cannot_be_deleted(self):
        proposal = self._lifecycle_waiting()
        self._return_for_update(proposal)
        for user in (self.staff, self.manager):
            record = proposal.with_user(user)
            self.assertFalse(record.can_delete_draft)
            with self.assertRaises(AccessError):
                record.unlink()

    def test_rp_1b_09_reject_records_history_and_notification(self):
        proposal = self._lifecycle_waiting()
        action = proposal.with_user(self.manager).action_open_reject_wizard()
        self.env[action["res_model"]].with_user(self.manager).with_context(
            **action["context"],
        ).create({"reject_reason": "  Không còn nhu cầu  "}).action_confirm_reject()
        self.assertEqual(proposal.state, "rejected")
        self.assertEqual(proposal.rejected_by_id, self.manager)
        self.assertTrue(proposal.rejected_date)
        self.assertEqual(proposal.reject_reason, "Không còn nhu cầu")
        self.assertTrue(any(proposal.reject_reason in m.body for m in self._proposal_messages(proposal, "comment")))
        notification = self._proposal_messages(proposal, "user_notification")[-1]
        self.assertEqual(notification.partner_ids, self.staff.partner_id)
        self.assertIn(proposal.reject_reason, notification.body)

    def test_rp_1b_10_employee_cannot_reject(self):
        proposal = self._lifecycle_waiting()
        with self.assertRaises(AccessError):
            proposal.action_open_reject_wizard()
        with self.assertRaises(AccessError):
            proposal._gs25_reject("Không có quyền")
        with self.assertRaises(AccessError):
            self.env["gs25.replenishment.reject.wizard"].with_user(self.staff).create({
                "proposal_id": proposal.id, "reject_reason": "Không có quyền",
            })

    def test_rp_1b_11_reject_requires_reason(self):
        proposal = self._lifecycle_waiting().with_user(self.manager)
        for reason in (False, "  \n\t"):
            with self.subTest(reason=reason), self.assertRaises(ValidationError):
                proposal._gs25_reject(reason)
        self.assertEqual(proposal.state, "waiting")

    def test_rp_1b_12_employee_cancels_own_waiting(self):
        proposal = self._lifecycle_waiting()
        self.assertTrue(proposal.can_cancel)
        self._cancel_proposal(proposal, self.staff, " Hủy nhu cầu ")
        self.assertEqual(proposal.state, "cancelled")
        self.assertEqual(proposal.cancelled_by_id, self.staff)
        self.assertTrue(proposal.cancelled_date)
        self.assertEqual(proposal.cancel_reason, "Hủy nhu cầu")
        self.assertFalse(proposal.can_cancel)
        self.assertTrue(any(proposal.cancel_reason in m.body for m in self._proposal_messages(proposal, "comment")))

    def test_rp_1b_13_employee_cancels_own_returned(self):
        proposal = self._lifecycle_waiting()
        self._return_for_update(proposal)
        self._cancel_proposal(proposal, self.staff)
        self.assertEqual(proposal.state, "cancelled")
        self.assertEqual(proposal.cancelled_by_id, self.staff)
        self.assertTrue(proposal.return_reason)

    def test_rp_1b_14_employee_cannot_cancel_other_draft_or_waiting(self):
        proposal = self._lifecycle_waiting(self.manager)
        with self.assertRaises(AccessError):
            proposal.with_user(self.central).action_cancel()
        other = self._numbering_draft(self.manager).with_user(self.staff)
        self.assertFalse(other.can_cancel)
        with self.assertRaises(AccessError):
            other.action_cancel()
        original = proposal.with_user(self.staff)
        with self.assertRaises(AccessError):
            original.action_cancel()
        forged = self.env["gs25.replenishment.lifecycle.wizard"].with_user(self.staff).create({
            "proposal_id": original.id, "operation": "cancel", "reason": "Không phải người lập",
        })
        with self.assertRaises(AccessError):
            forged.action_confirm()
        self._return_for_update(original)
        self.assertFalse(original.can_cancel)
        with self.assertRaises(AccessError):
            forged.action_confirm()

    def test_rp_1b_15_manager_cancels_waiting(self):
        proposal = self._lifecycle_waiting()
        self._cancel_proposal(proposal, self.manager)
        self.assertEqual(proposal.state, "cancelled")
        self.assertEqual(proposal.cancelled_by_id, self.manager)

    def test_rp_1b_16_manager_cancels_returned(self):
        proposal = self._lifecycle_waiting()
        self._return_for_update(proposal)
        self._cancel_proposal(proposal, self.manager)
        self.assertEqual(proposal.state, "cancelled")
        self.assertTrue(proposal.returned_date)

    def test_rp_1b_17_manager_cancels_approved_without_documents(self):
        proposal = self._approved_supply()
        self.assertTrue(proposal.with_user(self.manager).can_cancel)
        self._cancel_proposal(proposal, self.manager)
        self.assertEqual(proposal.state, "cancelled")
        self.assertTrue(proposal.approved_date)
        self.assertFalse(proposal.picking_ids)
        self.assertFalse(proposal.move_ids)

    def test_rp_1b_18_employee_cannot_cancel_approved(self):
        proposal = self._approved_supply().with_user(self.staff)
        self.assertFalse(proposal.can_cancel)
        with self.assertRaises(AccessError):
            proposal.action_cancel()
        with self.assertRaises(AccessError):
            proposal._gs25_cancel("Không có quyền")

    def test_rp_1b_19_cancel_blocked_by_existing_stock_documents(self):
        proposal = self._approved_supply().with_user(self.manager)
        wizard = self._lifecycle_wizard(proposal, self.manager, "cancel", "Kiểm tra xung đột")
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.central_warehouse.out_type_id.id,
            "location_id": self.central_warehouse.lot_stock_id.id,
            "location_dest_id": self.location.id,
            "gs25_proposal_id": proposal.id,
        })
        picking.action_cancel()
        self.assertEqual(picking.state, "cancel")
        self.assertFalse(proposal.can_cancel)
        self.assertFalse(proposal.can_order)
        with self.assertRaises(AccessError):
            wizard.action_confirm()
        self.assertEqual(proposal.state, "approved")

        move_values = {
            "product_id": self.product_snack.id,
            "product_uom_qty": 1,
            "location_id": self.central_warehouse.lot_stock_id.id,
            "location_dest_id": self.location.id,
        }
        direct = self._numbering_draft().with_user(self.manager)
        direct._gs25_write_internal({"state": "approved"})
        direct_move = self.env["stock.move"].create(dict(move_values, gs25_proposal_id=direct.id))
        direct_move._action_cancel()
        self.assertEqual(direct_move.state, "cancel")
        self.assertFalse(direct.picking_ids)
        with self.assertRaises(AccessError):
            direct.action_cancel()

        picking.unlink()
        self.assertFalse(proposal.picking_ids)
        line_move = self.env["stock.move"].create(dict(
            move_values, gs25_proposal_line_id=proposal.line_ids.id,
        ))
        self.assertFalse(proposal.move_ids)
        self.assertEqual(proposal.line_ids.supply_move_ids, line_move)
        with self.assertRaises(AccessError):
            proposal.action_cancel()

    def test_rp_1b_20_ordered_proposal_cannot_be_cancelled(self):
        proposal = self._approved_supply().with_user(self.manager)
        wizard = self._lifecycle_wizard(proposal, self.manager, "cancel", "Đã phát sinh cung ứng")
        proposal.action_create_supply_order()
        self.assertEqual(proposal.state, "ordered")
        self.assertTrue(proposal.picking_ids)
        self.assertFalse(proposal.can_cancel)
        with self.assertRaises(AccessError):
            wizard.action_confirm()

    def test_rp_1b_21_cancel_requires_reason(self):
        proposal = self._lifecycle_waiting()
        for reason in (False, "  \n\t"):
            with self.subTest(reason=reason), self.assertRaises(ValidationError):
                proposal._gs25_cancel(reason)
        wizard = self._lifecycle_wizard(proposal, self.staff, "cancel", "  ")
        with self.assertRaises(ValidationError):
            wizard.action_confirm()
        self.assertFalse(proposal.cancelled_date)
        self.assertEqual(proposal.state, "waiting")

    def test_rp_1b_22_terminal_states_are_read_only(self):
        proposal = self._lifecycle_waiting().with_user(self.manager)
        proposal._gs25_reject("Nhu cầu đã thay đổi")
        another = self._generate()
        another.action_submit()
        self._cancel_proposal(another, self.manager)
        for record, state in ((proposal, "rejected"), (another.with_user(self.manager), "cancelled")):
            with self.subTest(state=state):
                self.assertEqual(record.state, state)
                with self.assertRaises(AccessError):
                    record.write({"note": "Sửa phiếu đã đóng"})
                with self.assertRaises(AccessError):
                    record.line_ids.write({"approved_qty": 3})
                with self.assertRaises(AccessError):
                    record.line_ids.unlink()
                with self.assertRaises(AccessError):
                    record.unlink()
                with self.assertRaises(ValidationError):
                    record.action_submit()
                with self.assertRaises(ValidationError):
                    record.action_create_supply_order()

    def test_rp_1b_23_products_can_reappear_after_cancellation_and_rejection(self):
        proposal = self._lifecycle_waiting()
        self.assertFalse(self._generate())
        self._cancel_proposal(proposal, self.staff)
        next_proposal = self._generate()
        self.assertEqual(next_proposal.line_ids.product_id, self.product_snack)
        next_proposal.action_submit()
        next_proposal.with_user(self.manager)._gs25_reject("Ngừng bổ sung trong đợt này")
        self.assertEqual(self._generate().line_ids.product_id, self.product_snack)

    def test_rp_1b_24_multiple_return_and_resubmit_entries_preserved(self):
        proposal = self._lifecycle_waiting()
        first_send = proposal.submitted_date
        for reason in ("Đối chiếu lần một", "Đối chiếu lần hai"):
            self._return_for_update(proposal, reason)
            proposal.action_submit()
        messages = self._proposal_messages(proposal, "comment")
        history = messages.filtered(lambda message: (
            "Đã trả phiếu để bổ sung" in message.body or "Đã gửi lại phiếu" in message.body
        ))
        self.assertEqual(len(history), 4)
        self.assertIn("Đối chiếu lần một", history[0].body)
        self.assertIn("Đối chiếu lần hai", history[2].body)
        self.assertEqual(history.author_id, self.manager.partner_id | self.staff.partner_id)
        self.assertEqual(history[0].author_id, self.manager.partner_id)
        self.assertEqual(history[1].author_id, self.staff.partner_id)
        self.assertEqual(proposal.return_reason, "Đối chiếu lần hai")
        self.assertEqual(proposal.submitted_date, first_send)

    def test_rp_1b_25_return_and_resubmit_notification_recipients_and_link(self):
        proposal = self._lifecycle_waiting()
        self._return_for_update(proposal, "Kiểm tra <số liệu>")
        returned = self._proposal_messages(proposal, "user_notification")[-1]
        self.assertEqual(returned.partner_ids, self.staff.partner_id)
        self.assertIn("Kiểm tra &lt;số liệu&gt;", returned.body)
        link = f"/web#id={proposal.id}&amp;model={proposal._name}&amp;view_type=form"
        self.assertIn(link, returned.body)
        proposal.action_submit()
        resent = self._proposal_messages(proposal, "user_notification")[-1]
        self.assertIn(self.manager.partner_id, resent.partner_ids)
        self.assertFalse((self.staff.partner_id | self.central.partner_id) & resent.partner_ids)
        self.assertIn(proposal.name, resent.subject)
        self.assertIn(link, resent.body)

    def test_rp_1c_01_approval_quantities_follow_proposal_state(self):
        self._adjust_stock(self.product_snack, self.location, -45)
        proposal = self._generate()
        line = proposal.line_ids
        self.assertEqual(line.approved_qty, line.suggested_qty)
        self.assertTrue(proposal.suggested_qty_summary)
        self.assertFalse(proposal.planned_qty_summary or proposal.approved_qty_summary)
        self.assertFalse(line.planned_qty_display or line.approved_qty_display)

        proposal.action_submit()
        code = proposal.name
        line.with_user(self.manager).write({"approved_qty": 21, "adjust_reason": "Điều chỉnh nhu cầu"})
        planned = proposal.planned_qty_summary
        self.assertTrue(planned)
        self.assertTrue(line.planned_qty_display)
        self.assertFalse(proposal.approved_qty_summary or line.approved_qty_display)

        self._return_for_update(proposal)
        self.assertFalse(proposal.planned_qty_summary or proposal.approved_qty_summary)
        self.assertFalse(line.planned_qty_display or line.approved_qty_display)
        self.assertEqual(line.approved_qty, 21)

        proposal.action_submit()
        self.assertEqual(proposal.name, code)
        self.assertEqual(proposal.planned_qty_summary, planned)
        reviewed = proposal.with_user(self.manager)
        reviewed.action_approve()
        self.assertFalse(proposal.planned_qty_summary or line.planned_qty_display)
        self.assertEqual(proposal.approved_qty_summary, planned)
        self.assertEqual(line.approved_qty_display, formatLang(self.env, 21, dp="Product Unit"))
        reviewed.action_create_supply_order()
        self.assertEqual(proposal.approved_qty_summary, planned)
        self.assertEqual(proposal.name, code)
        self.assertTrue(proposal.move_ids)
        self.assertTrue(all(move.product_uom_qty == 21 for move in proposal.move_ids))

    def test_rp_1c_02_summary_aggregates_only_within_same_uom(self):
        kg = self.env.ref("uom.product_uom_kgm")
        weighed = self.env["product.product"].create({
            "name": "Sản phẩm cân theo kg", "type": "consu", "is_storable": True, "uom_id": kg.id,
        })
        proposal = self._numbering_draft()
        Line = self.env["gs25.replenishment.proposal.line"].with_context(gs25_proposal_internal=True)
        for product, qty in ((self.product_7up, 6), (self.product_snack, 4), (weighed, 5)):
            Line.create({
                "proposal_id": proposal.id, "product_id": product.id,
                "suggested_qty": qty, "approved_qty": qty,
            })
        expected = [
            "%s %s" % (formatLang(self.env, quantity, dp="Product Unit"), uom.name)
            for quantity, uom in ((10, self.product_7up.uom_id), (5, kg))
        ]
        self.assertEqual(proposal.total_suggested_qty, 15)
        self.assertCountEqual(proposal.suggested_qty_summary.split(" · "), expected)
        proposal.with_user(self.staff).action_submit()
        self.assertCountEqual(proposal.planned_qty_summary.split(" · "), expected)
        for part in expected:
            self.assertIn(part, self._proposal_messages(proposal, "user_notification")[-1].body)
        reviewer = proposal.with_user(self.manager)
        reject_action = reviewer.action_open_reject_wizard()
        reject = self.env[reject_action["res_model"]].with_user(self.manager).with_context(
            **reject_action["context"],
        ).create({"reject_reason": "Kiểm tra đơn vị"})
        self.assertEqual(reject.suggested_qty_summary, proposal.suggested_qty_summary)
        cancel = self._lifecycle_wizard(proposal, self.manager, "cancel", "Kiểm tra đơn vị")
        self.assertEqual(cancel.suggested_qty_summary, proposal.suggested_qty_summary)
        reviewer.action_approve()
        self.assertCountEqual(proposal.approved_qty_summary.split(" · "), expected)
        self._cancel_proposal(proposal, self.manager)
        self.assertCountEqual(proposal.approved_qty_summary.split(" · "), expected)

    def test_rp_1c_03_remove_lines_matches_role_and_state(self):
        self._adjust_stock(self.product_snack, self.location, -45)
        proposal = self._generate(self.manager)
        outsider = proposal.with_user(self.staff)
        self.assertFalse(outsider.can_remove_lines)
        self.assertTrue(proposal.can_remove_lines)
        with self.assertRaises(AccessError):
            outsider.line_ids.unlink()
        with self.assertRaises(AccessError):
            outsider.write({"line_ids": [(2, outsider.line_ids.id)]})

        proposal.action_submit()
        self.assertTrue(proposal.can_review)
        self.assertFalse(proposal.can_remove_lines)
        with self.assertRaises(AccessError):
            proposal.line_ids.unlink()
        with self.assertRaises(AccessError):
            proposal.write({"line_ids": [(2, proposal.line_ids.id)]})

        self._return_for_update(proposal)
        self.assertTrue(proposal.can_remove_lines)
        self.assertFalse(outsider.can_remove_lines)
        proposal.line_ids.unlink()
        self.assertFalse(proposal.line_ids)
        self.assertFalse(proposal.can_remove_lines)
        with self.assertRaises(ValidationError):
            proposal.action_submit()

    def test_rp_1c_04_presentation_views_preserve_actions_and_avoid_mixed_sums(self):
        Proposal = self.env["gs25.replenishment.proposal"].with_user(self.manager)
        Line = self.env["gs25.replenishment.proposal.line"].with_user(self.manager)
        prefix = "gs25_replenishment.view_gs25_replenishment_proposal_"

        def get_arch(model, suffix, view_type):
            view_id = self.env.ref(prefix + suffix).id
            return etree.fromstring(model.get_view(view_id, view_type)["arch"])

        form = get_arch(Proposal, "form", "form")
        line_widget = form.xpath(".//field[@name='line_ids']")[0]
        self.assertEqual(literal_eval(line_widget.get("options"))["delete"], [("can_remove_lines", "=", True)])
        planned = line_widget.xpath("./list/field[@name='approved_qty']")[0]
        self.assertEqual(planned.get("column_invisible"), "parent.state != 'waiting'")
        self.assertEqual(planned.get("readonly"), "not parent.can_review")
        self.assertTrue(line_widget.xpath("./list/field[@name='approved_qty_display']"))
        self.assertTrue(form.xpath(".//field[@name='returned_by_id' or @name='cancelled_by_id']"))

        listing = get_arch(Proposal, "list", "list")
        fields = listing.xpath("./field/@name")
        self.assertIn("display_name", fields)
        self.assertIn("planned_qty_summary", fields)
        self.assertIn("approved_qty_summary", fields)
        self.assertNotIn("total_approved_qty", fields)
        lines = get_arch(Line, "line_list", "list")
        self.assertFalse(lines.xpath("./field[@sum]"))
        self.assertTrue(lines.xpath("./field[@name='uom_id']"))
        pivot = get_arch(Line, "line_pivot", "pivot")
        self.assertEqual(pivot.get("js_class"), "gs25_proposal_line_pivot")
        self.assertFalse(pivot.xpath("./field[@type='measure' and not(@invisible='1')]"))
        for name in ("suggested_qty", "approved_qty"):
            self.assertTrue(pivot.xpath(f"./field[@name='{name}' and @invisible='1']"))
        title = self.env.ref("gs25_replenishment.menu_gs25_replenishment_root").name
        self.assertEqual(title, "GS25 Đặt bổ sung hàng hóa")
