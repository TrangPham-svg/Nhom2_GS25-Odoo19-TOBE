from math import isclose, isfinite

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools.float_utils import float_compare


# A04. THIẾT LẬP MỨC TỒN KHO TỐI THIỂU
class GS25StockWarehouseOrderpoint(models.Model):
    _inherit = "stock.warehouse.orderpoint"

    # 1. THÔNG TIN MỨC TỒN GS25
    gs25_is_replenishment = fields.Boolean(
        string="Áp dụng đặt hàng GS25",
        default=False,
        copy=False,
        help="Mức tồn được dùng để phát hiện sản phẩm cần bổ sung "
             "và lập phiếu đề xuất đặt hàng GS25.",
    )

    gs25_pack_qty = fields.Float(
        string="Bội số đặt hàng",
        digits="Product Unit",
        default=1.0,
        help="ĐVT tồn kho. Dùng để làm tròn trong chế độ thích ứng và tham chiếu trong chế độ cố định.",
    )

    gs25_note = fields.Char(string="Ghi chú GS25")

    gs25_minmax_method = fields.Selection(
        [("fixed", "Min–Max cố định"), ("adaptive", "Min–Max thích ứng")],
        required=True, default="fixed", string="Phương pháp Min–Max",
    )
    gs25_cycle_days = fields.Integer(string="Chu kỳ đặt hàng (ngày)")
    gs25_safety_stock = fields.Float(string="Tồn an toàn", digits="Product Unit")
    gs25_safety_stock_set = fields.Boolean(
        string="Đã thiết lập tồn an toàn",
        help="Đánh dấu khi đã chọn lượng tồn an toàn, kể cả khi chọn 0.",
    )

    def _gs25_adaptive_fields(self):
        return {"gs25_minmax_method", "gs25_cycle_days", "gs25_safety_stock", "gs25_safety_stock_set"}

    def _gs25_is_order_multiple(self, quantity, increment):
        return isclose(quantity, fields.Float.round(quantity, precision_rounding=increment),
                       rel_tol=0.0, abs_tol=1e-9)

    def _gs25_check_adaptive_pack(self, quantity):
        for rule in self.filtered(lambda op: op.gs25_minmax_method == "adaptive"):
            quantity = float(quantity)
            if (not isfinite(quantity) or quantity <= 0
                    or not rule._gs25_is_order_multiple(quantity, rule.product_uom.rounding)):
                raise ValidationError("Bội đặt phải tương thích với độ chính xác ĐVT.")

    @api.constrains("gs25_minmax_method", "gs25_cycle_days", "gs25_safety_stock", "gs25_safety_stock_set",
                    "gs25_pack_qty", "product_id", "gs25_is_replenishment")
    def _gs25_validate_adaptive_parameters(self):
        for rule in self:
            if rule.gs25_cycle_days < 0 or not isfinite(rule.gs25_safety_stock) or rule.gs25_safety_stock < 0:
                raise ValidationError("Chu kỳ hoặc tồn an toàn không hợp lệ.")
            if rule.gs25_minmax_method == "adaptive":
                if not rule.gs25_is_replenishment:
                    raise ValidationError("Chỉ áp dụng Min–Max thích ứng cho định mức GS25.")
                rule._gs25_check_adaptive_pack(rule.gs25_pack_qty)


    # 2. KIỂM TRA DỮ LIỆU
    @api.constrains(
        "gs25_is_replenishment",
        "gs25_pack_qty",
        "product_min_qty",
        "product_max_qty",
        "location_id",
        "warehouse_id",
        "company_id",
        "trigger",
    )
    def _check_gs25_replenishment_level(self):
        for orderpoint in self.filtered("gs25_is_replenishment"):
            if (
                not isfinite(orderpoint.product_min_qty)
                or orderpoint.product_min_qty < 0
            ):
                raise ValidationError(
                    "Mức tồn tối thiểu của %s không được âm."
                    % orderpoint.product_id.display_name
                )

            if (
                not isfinite(orderpoint.gs25_pack_qty)
                or orderpoint.gs25_pack_qty <= 0
            ):
                raise ValidationError(
                    "Bội số đặt hàng của %s phải lớn hơn 0."
                    % orderpoint.product_id.display_name
                )

            if (
                not isfinite(orderpoint.product_max_qty)
                or orderpoint.product_max_qty < orderpoint.product_min_qty
            ):
                raise ValidationError(
                    "Mức tồn tối đa của %s phải lớn hơn hoặc bằng mức tối thiểu."
                    % orderpoint.product_id.display_name
                )

            store_location = orderpoint.company_id._gs25_get_store_location()

            if not store_location:
                raise ValidationError("Chưa cấu hình vị trí tồn kho cửa hàng GS25.")

            if orderpoint.location_id != store_location:
                raise ValidationError(
                    "Mức tồn GS25 của %s phải được thiết lập tại vị trí %s."
                    % (
                        orderpoint.product_id.display_name,
                        store_location.complete_name,
                    )
                )

            if orderpoint.warehouse_id != orderpoint.company_id._gs25_get_store_warehouse():
                raise ValidationError("Quy tắc GS25 phải thuộc kho cửa hàng.")

            if orderpoint.trigger != "manual":
                raise ValidationError("Quy tắc GS25 phải sử dụng chế độ thủ công.")

    def _gs25_get_suggested_qty(self, forecast=None):
        self.ensure_one()
        if not self.active or not self.gs25_is_replenishment:
            return 0.0
        if forecast is None:
            forecast = self.warehouse_id._gs25_qualified_forecast(self.product_id)[self.product_id.id]["forecast"]
        if float_compare(
            forecast, self.product_min_qty,
            precision_rounding=self.product_uom.rounding,
        ) >= 0:
            return 0.0
        return max(0.0, self.product_uom.round(self.product_max_qty - forecast))

    # 3. LUÔN DÙNG CHẾ ĐỘ THỦ CÔNG
    # Mức tồn GS25 không để Odoo tự kích hoạt cung ứng,
    # vì đề xuất phải được quản lý cửa hàng xác nhận.
    @api.model_create_multi
    def create(self, vals_list):
        scoped = not self.env.su and self.env.user._gs25_inventory_role()
        if scoped:
            self._gs25_check_level_access()
        for vals in vals_list:
            if self._gs25_adaptive_fields().intersection(vals):
                self._gs25_check_level_access()
            if vals.get(
                "gs25_is_replenishment",
                self.default_get(["gs25_is_replenishment"]).get("gs25_is_replenishment"),
            ):
                self._gs25_check_level_access()
                vals["trigger"] = "manual"

        packs = [vals.get("gs25_pack_qty") for vals in vals_list]
        orderpoints = super().create(vals_list)
        for orderpoint, pack in zip(orderpoints, packs):
            if pack is not None:
                orderpoint._gs25_check_adaptive_pack(pack)
        adaptive_config = orderpoints.filtered(lambda op: op.gs25_minmax_method == "adaptive"
                                               or op.gs25_cycle_days or op.gs25_safety_stock
                                               or op.gs25_safety_stock_set)
        if adaptive_config:
            adaptive_config._gs25_check_level_access()
        if scoped or adaptive_config:
            (orderpoints if scoped else adaptive_config)._gs25_check_nvt_levels()
        return orderpoints

    def _gs25_level_fields(self):
        return self._gs25_adaptive_fields() | {
            "gs25_is_replenishment", "gs25_pack_qty", "gs25_note",
            "product_min_qty", "product_max_qty", "product_id",
            "location_id", "warehouse_id", "trigger", "active",
            "company_id", "route_id", "qty_multiple", "qty_to_order",
        }

    def write(self, vals):
        gs25_records = self.filtered("gs25_is_replenishment")
        adaptive_change = self._gs25_adaptive_fields().intersection(vals)
        if adaptive_change:
            self._gs25_check_level_access()
            self._gs25_check_nvt_levels()
        scoped = (not self.env.su and self.env.user._gs25_inventory_role()
                  and self._gs25_level_fields().intersection(vals))
        if scoped:
            self._gs25_check_level_access()
            self._gs25_check_nvt_levels()

        if (
            (gs25_records or vals.get("gs25_is_replenishment"))
            and self._gs25_level_fields().intersection(vals)
        ):
            self._gs25_check_level_access()

        if vals.get("gs25_is_replenishment") or (
            gs25_records and vals.get("trigger") == "auto"
        ):
            vals = dict(vals, trigger="manual")

        raw_pack = vals.get("gs25_pack_qty")
        result = super().write(vals)
        if raw_pack is not None:
            self._gs25_check_adaptive_pack(raw_pack)
        if scoped or adaptive_change:
            self._gs25_check_nvt_levels()
        return result

    def unlink(self):
        if not self.env.su and self.env.user._gs25_inventory_role():
            self._gs25_check_level_access()
            self._gs25_check_nvt_levels()
        return super().unlink()

    def _gs25_check_nvt_levels(self):
        if any(rule.company_id not in self.env.companies or not rule.warehouse_id.gs25_store_scope
               or rule.location_id.warehouse_id != rule.warehouse_id for rule in self):
            raise AccessError("Chỉ cấu hình định mức tại kho cửa hàng phụ trách.")

    def _gs25_check_level_access(self):
        if self.env.su:
            return

        if not self.env.user._gs25_is_nvt_replenishment_manager():
            raise AccessError(
                "Chỉ quản lý cửa hàng mới được thiết lập mức tồn kho GS25."
            )

    # 4. MỞ DANH SÁCH MỨC TỒN TỐI THIỂU CỦA CỬA HÀNG
    @api.model
    def action_gs25_open_min_levels(self):
        warehouse = self.env.company._gs25_get_store_warehouse()
        if not warehouse or not warehouse.lot_stock_id:
            raise ValidationError("Chưa cấu hình kho cửa hàng GS25.")

        return {
            "type": "ir.actions.act_window",
            "name": "Mức tồn kho tối thiểu",
            "res_model": "stock.warehouse.orderpoint",
            "view_mode": "list",
            "views": [(
                self.env.ref(
                    "gs25_replenishment.view_gs25_orderpoint_list"
                ).id,
                "list",
            )],
            "search_view_id": self.env.ref(
                "gs25_replenishment.view_gs25_orderpoint_search"
            ).id,
            "domain": [
                ("gs25_is_replenishment", "=", True),
                ("company_id", "=", self.env.company.id),
                ("location_id", "=", warehouse.lot_stock_id.id),
            ],
            "context": {
                "default_gs25_is_replenishment": True,
                "default_trigger": "manual",
                "default_warehouse_id": warehouse.id,
                "default_location_id": warehouse.lot_stock_id.id,
            },
        }
