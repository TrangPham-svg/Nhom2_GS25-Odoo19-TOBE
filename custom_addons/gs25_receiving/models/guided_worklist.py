from odoo import _, api, models
from odoo.exceptions import AccessError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    @api.model
    def action_gs25_gw_worklist(self, work):
        company_domain = [("company_id", "in", self.env.companies.ids)]
        intake_scope = [("gs25_receipt_scope", "=", True)]
        case_scope = [("picking_id.gs25_receipt_scope", "=", True)]
        owner = [("owner_id", "=", self.env.uid)]
        open_receiving = ["waiting", "counting", "quality", "ready", "stock_pending"]
        proposal_action = "gs25_replenishment.action_gs25_replenishment_proposals"
        case_action = "gs25_receiving.action_exception_supplement"
        receiver = "gs25_receiving.group_receiving_user"
        manager = "gs25_receiving.group_receiving_manager"
        warehouse = "gs25_receiving.group_receiving_warehouse"
        proposal_manager = "gs25_replenishment.group_gs25_replenishment_manager"
        dispatch_group = "gs25_replenishment.group_gs25_replenishment_central"
        actions = {
            "receiving": (
                receiver, False, _("Tiếp nhận, kiểm đếm, QC và lưu kho"),
                "gs25_receiving.action_receiving_picking",
                intake_scope + [("gs25_receiving_state", "in", open_receiving)],
            ),
            "shelf": (
                receiver, False, _("Có thể bổ sung lên kệ"), "gs25_receiving.action_shelf_need",
                [("active", "=", True), ("layout_id.active", "=", True), ("transfer_qty", ">", 0)],
            ),
            "employee_cases": (
                receiver, False, _("Hồ sơ ngoại lệ của tôi"), case_action,
                case_scope + owner + [("state", "in", ["draft", "supplement", "awaiting_info"])],
            ),
            "manager_cases": (
                manager, False, _("Hồ sơ cửa hàng trưởng cần xử lý"), case_action,
                case_scope + [("state", "in", ["submitted", "confirmed", "answered", "handling"])],
            ),
            "dw_cases": (
                warehouse, True, _("Hồ sơ kho tổng cần phản hồi"), "gs25_receiving.action_rc4_assigned",
                [("forwarded_at", "!=", False), ("state", "in", ["sent_dw", "verifying"])],
            ),
            "approvals": (
                proposal_manager, False, _("Đề xuất chờ duyệt"), proposal_action,
                [("state", "=", "waiting"), ("warehouse_id.gs25_store_scope", "=", True)],
            ),
            "supply": (
                proposal_manager, False, _("Theo dõi cung ứng"), proposal_action,
                [("state", "in", ["approved", "ordered"]), ("warehouse_id.gs25_store_scope", "=", True),
                 "|", ("state", "=", "approved"), ("picking_ids", "any", [("state", "not in", ["done", "cancel"])])],
            ),
            "dispatch": (
                dispatch_group, True, _("Chuẩn bị hàng và bàn giao"), "stock.action_picking_tree_all",
                [("gs25_proposal_id.state", "=", "ordered"), ("picking_type_code", "=", "outgoing"),
                 ("picking_type_id.warehouse_id.gs25_central_scope", "=", True),
                 ("location_dest_id.usage", "=", "transit"), ("state", "not in", ["done", "cancel"])],
            ),
        }
        if work not in actions:
            raise AccessError(_("Danh sách công việc không hợp lệ."))
        group, warehouse_work, name, action_id, domain = actions[work]
        role = self.env.user._gs25_inventory_role()
        if not self.env.user.has_group(group) or (role == "dw" and not warehouse_work):
            raise AccessError(_("Bạn không có quyền mở danh sách công việc này."))
        action = self.env["ir.actions.actions"]._for_xml_id(action_id)
        if not self.env[action["res_model"]].has_access("read"):
            raise AccessError(_("Bạn không có quyền đọc dữ liệu công việc."))
        action.update(name=name, domain=company_domain + domain, context={})
        if work == "dispatch":
            action["context"] = {"create": False, "delete": False}
        return action
