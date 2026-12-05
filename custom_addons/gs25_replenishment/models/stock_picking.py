from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    gs25_store_scope = fields.Boolean(compute="_compute_gs25_store_scope", store=True)
    gs25_central_scope = fields.Boolean(compute="_compute_gs25_store_scope", store=True)

    @api.depends("company_id.gs25_store_warehouse_id", "company_id.gs25_central_warehouse_id", "code")
    def _compute_gs25_store_scope(self):
        for warehouse in self:
            store = warehouse.company_id.gs25_store_warehouse_id
            central = warehouse.company_id.gs25_central_warehouse_id
            warehouse.gs25_store_scope = warehouse == store if store else warehouse.code == "NVT"
            warehouse.gs25_central_scope = warehouse == central if central else warehouse.code == "DW"


class StockPicking(models.Model):
    _inherit = "stock.picking"

    gs25_proposal_id = fields.Many2one(
        "gs25.replenishment.proposal",
        string="Phiếu đề xuất GS25",
        readonly=True,
        index=True,
        check_company=True,
        ondelete="restrict",
    )

    def _gs25_dx_dispatches(self):
        return self.sudo().filtered(lambda picking: picking.gs25_proposal_id and (
            picking.picking_type_id == picking.company_id._gs25_get_central_warehouse().out_type_id
            or (
                picking.picking_type_id.code == "outgoing"
                and picking.location_dest_id.usage == "transit"
            )
        ))

    def _gs25_check_dx_dispatch_actor(self, ordered_only=False):
        if self.env.uid == SUPERUSER_ID:
            return
        for picking in self._gs25_dx_dispatches():
            if ordered_only and picking.gs25_proposal_id.state != "ordered":
                continue
            central = picking.company_id._gs25_get_central_warehouse()
            if (not self.env.user.has_group("gs25_replenishment.group_gs25_replenishment_central")
                    or picking.company_id not in self.env.companies
                    or picking.gs25_proposal_id.state != "ordered"
                    or picking.picking_type_id != central.out_type_id
                    or picking.location_id != central.lot_stock_id
                    or picking.location_dest_id.usage != "transit"
                    or not picking.gs25_proposal_id.warehouse_id.gs25_store_scope):
                raise AccessError("Chỉ kho tổng được xác nhận xuất hàng trên tuyến cung ứng DX hợp lệ.")

    def write(self, vals):
        if not self.env.su:
            route = {"company_id", "gs25_proposal_id", "picking_type_id", "location_id", "location_dest_id"}
            if route.intersection(vals):
                for picking in self.sudo().filtered("gs25_proposal_id"):
                    if any(key in vals and vals[key] != picking[key].id for key in route):
                        raise AccessError("Không được thay đổi tuyến hoặc liên kết của chứng từ DX.")
        if vals.get("state") == "done":
            self._gs25_check_dx_dispatch_actor()
        return super().write(vals)

    def button_validate(self):
        self._gs25_check_dx_dispatch_actor()
        return super().button_validate()

    def action_confirm(self):
        if not self.env.su:
            self._gs25_check_dx_dispatch_actor(ordered_only=True)
        return super().action_confirm()

    def action_assign(self):
        if not self.env.su:
            self._gs25_check_dx_dispatch_actor(ordered_only=True)
        return super().action_assign()

    def _action_done(self):
        self._gs25_check_dx_dispatch_actor()
        return super()._action_done()


class StockMove(models.Model):
    _inherit = "stock.move"

    gs25_proposal_id = fields.Many2one(
        "gs25.replenishment.proposal",
        string="Phiếu đề xuất GS25",
        readonly=True,
        index=True,
        check_company=True,
        ondelete="restrict",
    )

    gs25_proposal_line_id = fields.Many2one(
        "gs25.replenishment.proposal.line",
        string="Dòng đề xuất GS25",
        readonly=True,
        index=True,
        ondelete="restrict",
    )

    def write(self, vals):
        if not self.env.su:
            route = {"company_id", "gs25_proposal_id", "gs25_proposal_line_id", "location_id", "location_dest_id"}
            if route.intersection(vals):
                for move in self.sudo().filtered(lambda move: move.picking_id.gs25_proposal_id):
                    if any(key in vals and vals[key] != move[key].id for key in route):
                        raise AccessError("Không được thay đổi tuyến hoặc liên kết của dịch chuyển DX.")
            if "picking_id" in vals:
                target = self.env["stock.picking"].sudo().browse(vals["picking_id"])
                if self.sudo().filtered(lambda move: move.picking_id.gs25_proposal_id
                                         and move.picking_id.gs25_proposal_id != target.gs25_proposal_id):
                    raise AccessError("Không được tách dịch chuyển khỏi chứng từ cung ứng DX.")
        if vals.get("state") == "done":
            self.picking_id._gs25_check_dx_dispatch_actor()
        return super().write(vals)

    def _action_done(self, cancel_backorder=False):
        self.picking_id._gs25_check_dx_dispatch_actor()
        return super()._action_done(cancel_backorder=cancel_backorder)

    def _prepare_procurement_values(self):
        values = super()._prepare_procurement_values()
        if self.gs25_proposal_id:
            values.update({
                "gs25_proposal_id": self.gs25_proposal_id.id,
                "gs25_proposal_line_id": self.gs25_proposal_line_id.id,
            })
        return values

    def _key_assign_picking(self):
        return (*super()._key_assign_picking(), self.gs25_proposal_id.id)

    def _search_picking_for_assignation_domain(self):
        domain = super()._search_picking_for_assignation_domain()
        return domain + [("gs25_proposal_id", "=", self.gs25_proposal_id.id or False)]

    def _get_new_picking_values(self):
        values = super()._get_new_picking_values()
        values["gs25_proposal_id"] = self.gs25_proposal_id.id or False
        return values

    def _prepare_merge_moves_distinct_fields(self):
        return super()._prepare_merge_moves_distinct_fields() + [
            "gs25_proposal_id", "gs25_proposal_line_id",
        ]


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    def _action_done(self):
        (self.picking_id | self.move_id.picking_id)._gs25_check_dx_dispatch_actor()
        return super()._action_done()


class StockRule(models.Model):
    _inherit = "stock.rule"

    def run_scheduler(self, use_new_cursor=False, company_id=False):
        if not self.env.su and not self.env.user.has_group("stock.group_stock_manager"):
            raise AccessError("Chỉ quản trị viên Inventory được chạy trình lên lịch kho.")
        return super().run_scheduler(use_new_cursor=use_new_cursor, company_id=company_id)

    def _get_custom_move_fields(self):
        return super()._get_custom_move_fields() + [
            "gs25_proposal_id", "gs25_proposal_line_id",
        ]
