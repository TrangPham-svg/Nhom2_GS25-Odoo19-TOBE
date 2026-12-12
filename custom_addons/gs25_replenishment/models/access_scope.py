from contextlib import contextmanager
from contextvars import ContextVar

from odoo import api, models
from odoo.exceptions import AccessError


DW_GROUPS = ("gs25_replenishment.group_gs25_replenishment_central",
             "gs25_receiving.group_receiving_warehouse")
NVT_GROUPS = ("gs25_replenishment.group_gs25_replenishment_user",
              "gs25_receiving.group_receiving_user", "gs25_date_check.group_gs25_date_check_user")
MANAGER_GROUPS = ("gs25_replenishment.group_gs25_replenishment_manager",
                  "gs25_receiving.group_receiving_manager", "gs25_date_check.group_gs25_date_check_manager")
STOCK_COUNT_FIELDS = {"inventory_quantity", "inventory_quantity_set", "inventory_date", "user_id"}
QUANT_IDENTITY_FIELDS = {"location_id", "product_id", "lot_id", "package_id", "owner_id", "company_id"}
_native_inventory = ContextVar("gs25_native_inventory", default=False)


@contextmanager
def native_inventory_operation():
    token = _native_inventory.set(True)
    try:
        yield
    finally:
        _native_inventory.reset(token)


class GS25User(models.Model):
    _inherit = "res.users"

    def _gs25_has_any_role(self, groups):
        return any(self.env.ref(group, raise_if_not_found=False) and self.has_group(group) for group in groups)

    def _gs25_inventory_role(self):
        if self.has_group("base.group_system"):
            return False
        if self._gs25_has_any_role(DW_GROUPS):
            return "dw"
        if self._gs25_has_any_role(NVT_GROUPS):
            return "nvt"
        return False

    def _gs25_inventory_quant_domain(self):
        return self._gs25_warehouse_domain("location_id.warehouse_id")

    def _gs25_warehouse_domain(self, warehouse_field):
        role = self._gs25_inventory_role()
        if role == "dw":
            return [(warehouse_field + ".gs25_central_scope", "=", True)]
        if role == "nvt":
            return [(warehouse_field + ".gs25_store_scope", "=", True)]
        return [(1, "=", 1)]

    def _gs25_picking_read_domain(self, prefix=""):
        role = self._gs25_inventory_role()
        if not role:
            return [(1, "=", 1)]
        scope = "central" if role == "dw" else "store"
        linked = [(prefix + "gs25_proposal_id.state", "in", ["ordered"] if role == "dw" else ["approved", "ordered"])]
        if "gs25.receiving.exception" in self.env:
            linked = ["|", "|", *linked,
                      (prefix + "gs25_related_receipt_ids.gs25_exception_ids.forwarded_at", "!=", False),
                      (prefix + "gs25_resolution_plan_id.line_id.exception_id.forwarded_at", "!=", False)]
            if role == "dw":
                linked = ["|", *linked, (prefix + "gs25_exception_ids.forwarded_at", "!=", False)]
        return ["|", (prefix + "picking_type_id.warehouse_id.gs25_" + scope + "_scope", "=", True), *linked]

    def _gs25_move_read_domain(self):
        role = self._gs25_inventory_role()
        if not role:
            return [(1, "=", 1)]
        scope = "central" if role == "dw" else "store"
        field = ".warehouse_id.gs25_" + scope + "_scope"
        return ["|", *self._gs25_picking_read_domain("picking_id."), "&", ("picking_id", "=", False), "|",
                ("location_id" + field, "=", True), ("location_dest_id" + field, "=", True)]

    def _gs25_is_nvt_replenishment_manager(self):
        return self._gs25_inventory_role() != "dw" and self.has_group(
            "gs25_replenishment.group_gs25_replenishment_manager"
        )


class GS25Menu(models.Model):
    _inherit = "ir.ui.menu"

    def _visible_menu_ids(self, debug=False):
        visible = super()._visible_menu_ids(debug=debug)
        if self.env.user._gs25_inventory_role() != "dw":
            return visible
        hidden = {
            menu.id for name in (
                "gs25_date_check.menu_gs25_date_check_root",
                "gs25_replenishment.menu_gs25_replenishment_reporting",
                "gs25_replenishment.menu_gs25_replenishment_config",
                "gs25_replenishment.menu_gs25_pos_sale_imports",
                "gs25_receiving.menu_receiving_picking",
                "gs25_receiving.menu_receiving_reports",
                "gs25_receiving.menu_receiving_config",
            )
            if (menu := self.env.ref(name, raise_if_not_found=False))
        }
        return visible - hidden


class StockQuant(models.Model):
    _inherit = "stock.quant"

    def _gs25_check_count_location(self, locations, role):
        warehouse_scope = "gs25_central_scope" if role == "dw" else "gs25_store_scope"
        if not locations or any(location.usage != "internal" or location.company_id not in self.env.companies
                                or not location.warehouse_id[warehouse_scope] for location in locations):
            raise AccessError("Chỉ ghi kiểm kê tại vị trí nội bộ thuộc kho được phân công.")
        configs = self.env.get("gs25.receiving.quarantine.config")
        if configs is not None:
            ancestors = {int(node) for location in locations for node in location.parent_path.split("/") if node}
            if configs.sudo().search_count([("root_id", "in", list(ancestors))], limit=1):
                raise AccessError("Hàng cách ly phải được đối soát theo hồ sơ nghiệp vụ tương ứng.")

    @api.model_create_multi
    def create(self, vals_list):
        role = self.env.user._gs25_inventory_role() if not self.env.su else False
        if role:
            fields_to_check = QUANT_IDENTITY_FIELDS | STOCK_COUNT_FIELDS
            forbidden = {"quantity", "reserved_quantity", "inventory_quantity_auto_apply"}
            if any("default_" + field in self.env.context for field in forbidden):
                raise AccessError("Không dùng giá trị mặc định để ghi tồn hoặc giữ chỗ.")
            defaults = self.default_get(list(fields_to_check))
            for vals in vals_list:
                effective = dict(defaults, **vals)
                if (not self._is_inventory_mode() or "inventory_quantity" not in effective
                        or not vals.keys() <= fields_to_check):
                    raise AccessError("Chỉ tạo dòng ghi đếm bằng chức năng kiểm kê chuẩn.")
                self._gs25_check_count_location(self.env["stock.location"].browse(effective.get("location_id")), role)
        return super().create(vals_list)

    def write(self, vals):
        role = self.env.user._gs25_inventory_role() if not self.env.su else False
        if role and vals and not _native_inventory.get():
            if not vals.keys() <= STOCK_COUNT_FIELDS:
                raise AccessError("Dùng chứng từ Inventory hợp lệ để thay đổi tồn hoặc giữ chỗ.")
            self._gs25_check_count_location(self.location_id, role)
        return super().write(vals)

    def _apply_inventory(self, date=None):
        role = self.env.user._gs25_inventory_role() if not self.env.su else False
        if role:
            if role != "nvt" or not self.env.user._gs25_has_any_role(MANAGER_GROUPS):
                raise AccessError("Quản lý NVT xác nhận kiểm kê NVT. Kiểm kê DW do quản trị viên xác nhận.")
            self.check_access("write")
            self._gs25_check_count_location(self.location_id, role)
        with native_inventory_operation():
            return super()._apply_inventory(date)

    def action_clear_inventory_quantity(self):
        role = self.env.user._gs25_inventory_role() if not self.env.su else False
        if role:
            self.check_access("write")
            self._gs25_check_count_location(self.location_id, role)
        with native_inventory_operation():
            return super().action_clear_inventory_quantity()

    def unlink(self):
        if not self.env.su and self.env.user._gs25_inventory_role():
            raise AccessError("Không xóa trực tiếp dòng tồn kho.")
        return super().unlink()

    def move_quants(self, *args, **kwargs):
        if not self.env.su and self.env.user._gs25_inventory_role():
            raise AccessError("Dùng phiếu điều chuyển nghiệp vụ để di chuyển hàng.")
        return super().move_quants(*args, **kwargs)


class StockScrap(models.Model):
    _inherit = "stock.scrap"

    def do_scrap(self):
        role = self.env.user._gs25_inventory_role() if not self.env.su else False
        if role:
            if role != "nvt" or not self.env.user._gs25_has_any_role(MANAGER_GROUPS):
                raise AccessError("Chỉ quản lý NVT được xác nhận loại bỏ hàng của NVT.")
            if any(scrap.company_id not in self.env.companies
                   or not scrap.location_id.warehouse_id.gs25_store_scope for scrap in self):
                raise AccessError("Không được xác nhận loại bỏ bên ngoài kho NVT.")
            if not _native_inventory.get() and any(
                not getattr(scrap, "_gs25_dc_native_allowed", lambda: False)() for scrap in self
            ):
                raise AccessError("Xác nhận loại bỏ qua phương án Date Check hoặc Receiving đã được duyệt.")
        with native_inventory_operation():
            return super().do_scrap()


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _gs25_can_manage_nvt_transfer(self, picking_type, locations):
        if (picking_type != picking_type.warehouse_id.int_type_id or not picking_type.warehouse_id.gs25_store_scope
                or not self.env.user._gs25_has_any_role(MANAGER_GROUPS) or not locations
                or any(location.warehouse_id != picking_type.warehouse_id for location in locations)):
            return False
        self.env["stock.quant"]._gs25_check_count_location(locations, "nvt")
        layouts = self.env.get("gs25.receiving.shelf.layout")
        if layouts is not None:
            shelves = layouts.sudo().search([
                ("active", "=", True), ("warehouse_id", "=", picking_type.warehouse_id.id),
            ]).shelf_id
            if shelves and self.env["stock.location"].search_count([
                ("id", "in", locations.ids), ("id", "child_of", shelves.ids),
            ], limit=1):
                raise AccessError("Điều chuyển liên quan kệ bán hàng phải đi qua nghiệp vụ bổ sung lên kệ.")
        return True

    def _gs25_native_picking_actor(self):
        role = self.env.user._gs25_inventory_role() if not self.env.su else False
        if not role or _native_inventory.get():
            return
        for picking in self:
            if (getattr(picking, "_gs25_dc_native_allowed", lambda: False)()
                    or getattr(picking, "_gs25_dc_native_creation", lambda: False)()):
                continue
            if picking.company_id not in self.env.companies:
                raise AccessError("Công ty chứng từ nằm ngoài phạm vi thao tác của bạn.")
            picking_type = picking.picking_type_id
            own_scope = picking_type.warehouse_id.gs25_central_scope if role == "dw" else (
                picking_type.warehouse_id.gs25_store_scope
            )
            if own_scope and (picking.gs25_proposal_id
                              or getattr(picking, "_gs25_is_managed_stock", lambda: False)()):
                continue
            if role == "nvt" and self._gs25_can_manage_nvt_transfer(
                picking_type, picking.location_id | picking.location_dest_id,
            ):
                continue
            raise AccessError("Chỉ thao tác chứng từ thuộc kho phụ trách qua quy trình được phép.")

    def _gs25_check_move_locations(self, vals):
        if self.env.su or _native_inventory.get() or not self.env.user._gs25_inventory_role():
            return
        self._gs25_native_picking_actor()
        for field in ("location_id", "location_dest_id"):
            if field not in vals:
                continue
            location = self.env["stock.location"].browse(vals[field])
            if not location or any(
                picking[field] != location and (
                    not picking[field].warehouse_id or picking[field].warehouse_id != location.warehouse_id
                    or location.usage != "internal"
                ) for picking in self
            ):
                raise AccessError("Vị trí dòng hàng phải thuộc tuyến của chứng từ.")

    @api.model_create_multi
    def create(self, vals_list):
        from .stock_picking import _dispatch_validation

        role = self.env.user._gs25_inventory_role() if not self.env.su else False
        if role and not (_native_inventory.get() or _dispatch_validation.get()
                         or getattr(self, "_gs25_dc_native_creation", lambda: False)()):
            fields_to_check = ["picking_type_id", "location_id", "location_dest_id", "company_id"]
            defaults = self.default_get(fields_to_check)
            for vals in vals_list:
                effective = dict(defaults, **vals)
                picking_type = self.env["stock.picking.type"].browse(effective.get("picking_type_id"))
                locations = self.env["stock.location"].browse([
                    location for location in (effective.get("location_id"), effective.get("location_dest_id"))
                    if location
                ])
                if role != "nvt" or not self._gs25_can_manage_nvt_transfer(picking_type, locations):
                    raise AccessError("Tạo chứng từ qua chức năng GS25 tương ứng với nghiệp vụ và kho.")
        return super().create(vals_list)

    def button_validate(self):
        self._gs25_native_picking_actor()
        return super().button_validate()

    def action_confirm(self):
        self._gs25_native_picking_actor()
        return super().action_confirm()

    def action_assign(self):
        self._gs25_native_picking_actor()
        return super().action_assign()

    def action_cancel(self):
        self._gs25_native_picking_actor()
        return super().action_cancel()

    def write(self, vals):
        sensitive = {"location_id", "location_dest_id", "picking_type_id", "company_id",
                     "state", "move_ids", "move_line_ids", "move_ids_without_package"}
        if sensitive.intersection(vals):
            self._gs25_native_picking_actor()
            role = self.env.user._gs25_inventory_role() if not self.env.su else False
            if role and not _native_inventory.get():
                if vals.get("state") == "done":
                    raise AccessError("Xác nhận chứng từ bằng nghiệp vụ kho tương ứng.")
                route = {"location_id", "location_dest_id", "picking_type_id", "company_id"}
                for picking in self:
                    if picking.state == "done":
                        raise AccessError("Không sửa tuyến, trạng thái hoặc dòng hàng của chứng từ đã hoàn tất.")
                    if any(field in vals and picking[field].id != vals[field] for field in route):
                        raise AccessError("Không đổi tuyến đã ghi trên chứng từ kho GS25.")
        return super().write(vals)


class StockMove(models.Model):
    _inherit = "stock.move"

    @api.model_create_multi
    def create(self, vals_list):
        from .stock_picking import _dispatch_validation

        if (not self.env.su and self.env.user._gs25_inventory_role()
                and not (_native_inventory.get() or _dispatch_validation.get())
                and any(vals.get("state", self.env.context.get("default_state")) == "done" for vals in vals_list)):
            raise AccessError("Không tạo trực tiếp dịch chuyển kho đã hoàn tất.")
        for vals in vals_list:
            picking = self.env["stock.picking"].browse(vals.get("picking_id", self.env.context.get("default_picking_id")))
            if picking:
                picking._gs25_check_move_locations(vals)
        return super().create(vals_list)

    def write(self, vals):
        protected = {"location_id", "location_dest_id", "product_id", "product_uom", "product_uom_qty",
                     "quantity", "state", "picking_id", "move_line_ids"}
        if protected.intersection(vals) and not _native_inventory.get() and not self.env.su:
            self.picking_id._gs25_check_move_locations(vals)
            if self.env.user._gs25_inventory_role() and (
                vals.get("state") == "done" or self.filtered_domain([("state", "=", "done")])
            ):
                raise AccessError("Không sửa dòng hàng đã hoàn tất.")
        return super().write(vals)

    def _action_done(self, cancel_backorder=False):
        if not self.env.su and not _native_inventory.get() and self.env.user._gs25_inventory_role():
            self.picking_id._gs25_native_picking_actor()
            if self.filtered(lambda move: not move.picking_id):
                raise AccessError("Dịch chuyển độc lập phải đi qua nghiệp vụ kiểm kê hoặc loại bỏ đã xác minh.")
        with native_inventory_operation():
            return super()._action_done(cancel_backorder=cancel_backorder)


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and not _native_inventory.get() and self.env.user._gs25_inventory_role():
            for vals in vals_list:
                move = self.env["stock.move"].browse(vals.get("move_id", self.env.context.get("default_move_id")))
                picking = move.picking_id or self.env["stock.picking"].browse(
                    vals.get("picking_id", self.env.context.get("default_picking_id"))
                )
                picking._gs25_check_move_locations(vals)
                if move.state == "done":
                    raise AccessError("Không thêm dòng thao tác vào dịch chuyển đã hoàn tất.")
        return super().create(vals_list)

    def write(self, vals):
        protected = {"location_id", "location_dest_id", "product_id", "product_uom_id", "quantity", "lot_id",
                     "owner_id", "package_id", "result_package_id", "move_id", "picking_id"}
        if (protected.intersection(vals) and not self.env.su and not _native_inventory.get()
                and self.env.user._gs25_inventory_role()):
            (self.picking_id | self.move_id.picking_id)._gs25_check_move_locations(vals)
            if self.filtered_domain([("state", "=", "done")]):
                raise AccessError("Không sửa dòng thao tác kho đã hoàn tất.")
        return super().write(vals)


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _gs25_check_master_data(self):
        if not self.env.su and self.env.user._gs25_inventory_role():
            raise AccessError("Dữ liệu gốc sản phẩm do quản trị viên quản lý.")

    @api.model_create_multi
    def create(self, vals_list):
        self._gs25_check_master_data()
        return super().create(vals_list)

    def write(self, vals):
        self._gs25_check_master_data()
        return super().write(vals)

    def unlink(self):
        self._gs25_check_master_data()
        return super().unlink()


class ProductVariant(models.Model):
    _inherit = "product.product"

    @api.model_create_multi
    def create(self, vals_list):
        self.env["product.template"]._gs25_check_master_data()
        return super().create(vals_list)

    def write(self, vals):
        self.env["product.template"]._gs25_check_master_data()
        return super().write(vals)

    def unlink(self):
        self.env["product.template"]._gs25_check_master_data()
        return super().unlink()
