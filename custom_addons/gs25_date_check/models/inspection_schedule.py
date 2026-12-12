from dateutil.relativedelta import relativedelta
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from .weekly_inspection import MANAGER, USER


class DateCheckSchedule(models.Model):
    _name = "gs25.date.check.schedule"
    _description = "Lịch kiểm tra hạn sử dụng"
    _inherit = "mail.thread"
    _check_company_auto = True
    _order = "next_due_at, id"

    name = fields.Char(required=True, string="Công việc")
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, readonly=True)
    active = fields.Boolean(default=True)
    assignee_id = fields.Many2one("res.users", required=True, string="Người phụ trách")
    product_id = fields.Many2one("product.product", check_company=True, string="Sản phẩm")
    category_id = fields.Many2one("product.category", string="Danh mục")
    location_id = fields.Many2one("stock.location", check_company=True, string="Vị trí kiểm tra")
    next_due_at = fields.Datetime(required=True, default=fields.Datetime.now, index=True, string="Lịch thực hiện")
    repeat_count = fields.Integer(required=True, default=1, string="Chu kỳ")
    repeat_unit = fields.Selection([("days", "Ngày"), ("weeks", "Tuần"), ("months", "Tháng")],
                                   default="weeks", required=True, string="Đơn vị chu kỳ")
    last_checked_at = fields.Datetime(readonly=True, copy=False, string="Lần thực hiện gần nhất")
    last_checked_by_id = fields.Many2one("res.users", readonly=True, copy=False, string="Người thực hiện gần nhất")
    notified_due_at = fields.Datetime(readonly=True, copy=False)
    due_state = fields.Selection([
        ("upcoming", "Sắp đến"), ("due", "Đến hạn hôm nay"), ("late", "Quá hạn"),
    ], compute="_compute_due_state", string="Tình trạng")

    _positive_repeat = models.Constraint("CHECK(repeat_count > 0)", "Chu kỳ phải lớn hơn 0.")

    @api.depends("next_due_at")
    @api.depends_context("tz")
    def _compute_due_state(self):
        today = fields.Date.context_today(self)
        for schedule in self:
            local = fields.Datetime.context_timestamp(schedule, schedule.next_due_at).date() if schedule.next_due_at else today
            schedule.due_state = "late" if local < today else "due" if local == today else "upcoming"

    @api.constrains("assignee_id", "company_id", "location_id", "product_id", "category_id")
    def _check_scope(self):
        for schedule in self:
            person = schedule.assignee_id
            if (schedule.company_id not in person.company_ids or person.share or not person.active
                    or not person.has_group(USER)
                    or self.env["gs25.date.check.record"]._gs25_is_warehouse_actor(person)):
                raise ValidationError("Chọn người phụ trách Date Check thuộc công ty NVT.")
            if schedule.product_id and schedule.category_id:
                raise ValidationError("Chọn sản phẩm hoặc danh mục cho lịch.")
            if schedule.location_id:
                root = self.env["stock.lot"].with_company(schedule.company_id)._get_gs25_nvt_location()
                if (not root or schedule.location_id.usage != "internal"
                        or root.id not in {int(node) for node in schedule.location_id.parent_path.split("/") if node}):
                    raise ValidationError("Vị trí lịch phải thuộc phạm vi tồn bán NVT.")

    def _gs25_matches_product(self, product):
        self.ensure_one()
        if self.product_id:
            return self.product_id == product
        if self.category_id and product:
            return self.category_id.id in {int(node) for node in product.categ_id.parent_path.split("/") if node}
        return True

    def _gs25_lock(self):
        self.check_access("read")
        self.flush_recordset()
        self.env.cr.execute(
            "SELECT id FROM gs25_date_check_schedule WHERE id IN %s ORDER BY id FOR UPDATE", (tuple(self.ids),),
        )
        self.invalidate_recordset()
        self.check_access("read")

    @api.model_create_multi
    def create(self, vals_list):
        protected = {"last_checked_at", "last_checked_by_id", "notified_due_at"}
        if any(protected.intersection(vals) for vals in vals_list):
            raise AccessError("Dùng thao tác ghi nhận công việc để lưu lịch sử.")
        context = {key: val for key, val in self.env.context.items() if key[8:] not in protected
                   or not key.startswith("default_")}
        return super(DateCheckSchedule, self.with_context(context)).create(vals_list)

    def write(self, vals):
        if {"last_checked_at", "last_checked_by_id", "notified_due_at"}.intersection(vals):
            raise AccessError("Dùng thao tác ghi nhận công việc để lưu lịch sử.")
        if self.ids:
            self._gs25_lock()
        return super().write(vals)

    def action_log_normal(self):
        self.ensure_one()
        self.check_access("read")
        return {"type": "ir.actions.act_window", "name": "Ghi nhận kiểm tra bình thường",
                "res_model": "gs25.date.check.visit", "view_mode": "form", "target": "new",
                "context": {"default_schedule_id": self.id, "default_expected_due_at": self.next_due_at}}

    def _gs25_complete_occurrence(self, now, actor):
        next_due = self.next_due_at
        while next_due <= now:
            next_due += relativedelta(**{self.repeat_unit: self.repeat_count})
        return super(DateCheckSchedule, self.sudo()).write({
            "last_checked_at": now, "last_checked_by_id": actor.id, "next_due_at": next_due,
        })

    @api.model
    def _gs25_cron_due(self):
        now = fields.Datetime.now()
        schedules = self.search([("next_due_at", "<=", now)], order="id")
        for schedule in schedules:
            schedule._gs25_lock()
            if not schedule.active or schedule.next_due_at > now or schedule.notified_due_at == schedule.next_due_at:
                continue
            users = schedule.assignee_id | self.env.ref(MANAGER).sudo().all_user_ids
            users = users.filtered(lambda user: (
                user.active and not user.share and user.has_group(USER) and schedule.company_id in user.company_ids
                and not self.env["gs25.date.check.record"]._gs25_is_warehouse_actor(user)
                and schedule.with_user(user).with_context(
                    allowed_company_ids=[schedule.company_id.id]
                ).has_access("read")
            ))
            if users:
                schedule.with_context(mail_notify_force_send=False).message_notify(
                    partner_ids=users.partner_id.ids, author_id=self.env.ref("base.partner_root").id,
                    subject="GS25 - Lịch kiểm tra hạn sử dụng đến hạn",
                    body=Markup('<p><a href="/odoo/gs25.date.check.schedule/%s">%s</a></p>')
                    % (schedule.id, schedule.display_name),
                )
                super(DateCheckSchedule, schedule).write({"notified_due_at": schedule.next_due_at})


class DateCheckVisit(models.Model):
    _name = "gs25.date.check.visit"
    _description = "Lượt kiểm tra hạn sử dụng bình thường"
    _rec_name = "checked_at"
    _order = "checked_at desc, id desc"

    schedule_id = fields.Many2one("gs25.date.check.schedule", ondelete="restrict", string="Lịch kiểm tra")
    company_id = fields.Many2one("res.company", required=True, readonly=True)
    lot_id = fields.Many2one("stock.lot", ondelete="restrict", string="Lô đã kiểm")
    product_id = fields.Many2one("product.product", readonly=True, string="Sản phẩm trong phạm vi")
    category_id = fields.Many2one("product.category", readonly=True, string="Danh mục trong phạm vi")
    location_id = fields.Many2one("stock.location", readonly=True, string="Vị trí trong phạm vi")
    due_at = fields.Datetime(readonly=True, string="Lịch dự kiến")
    expected_due_at = fields.Datetime(string="Mốc lịch lúc mở")
    checked_at = fields.Datetime(readonly=True, required=True, string="Thực hiện lúc")
    checked_by_id = fields.Many2one("res.users", readonly=True, required=True, string="Người thực hiện")
    note = fields.Text(required=True, string="Kết quả và phạm vi đã kiểm tra")

    @api.onchange("schedule_id")
    def _onchange_schedule_id(self):
        self.expected_due_at = self.schedule_id.next_due_at

    @api.model_create_multi
    def create(self, vals_list):
        actor = self.env.user
        if not actor.has_group(USER) or self.env["gs25.date.check.record"]._gs25_is_warehouse_actor(actor):
            raise AccessError("Chỉ nhân viên Date Check NVT được ghi nhận lượt kiểm tra.")
        rows = []
        for vals in vals_list:
            if vals.keys() - {"schedule_id", "lot_id", "note", "expected_due_at"}:
                raise AccessError("Không được tự gán người thực hiện hoặc dữ liệu lịch sử.")
            vals = dict(self.default_get(["schedule_id", "lot_id", "note", "expected_due_at"]), **vals)
            lot = self.env["stock.lot"].browse(vals.get("lot_id")).exists()
            schedule = self.env["gs25.date.check.schedule"].browse(vals.get("schedule_id")).exists()
            now = fields.Datetime.now()
            if not (vals.get("note") or "").strip() or not (lot or schedule):
                raise ValidationError("Ghi phạm vi và kết quả thực tế. Khi kiểm ngoài lịch, hãy chọn lô đã kiểm.")
            if schedule:
                schedule._gs25_lock()
                if (not schedule.active or schedule.assignee_id != actor or schedule.company_id != self.env.company
                        or lot and not schedule._gs25_matches_product(lot.product_id)):
                    raise AccessError("Công việc hoặc lô không thuộc phạm vi được phân công.")
                if fields.Datetime.to_datetime(vals.get("expected_due_at")) != schedule.next_due_at:
                    raise ValidationError("Lịch đã thay đổi. Mở lại công việc để ghi kết quả.")
            if lot:
                lot.check_access("read")
                if (lot.company_id and lot.company_id != self.env.company or lot.gs25_nvt_quantity <= 0
                        or lot.expiration_date and lot.expiration_date <= now):
                    raise ValidationError("Chỉ ghi kết quả bình thường cho lô trong tồn bán và chưa hết hạn.")
                if schedule.location_id and not any(
                    schedule.location_id.id in {int(node) for node in q.location_id.parent_path.split("/") if node}
                    for q in lot.sudo()._get_gs25_nvt_quants().filtered(lambda row: row.quantity > 0)
                ):
                    raise ValidationError("Lô không có tồn tại vị trí của lịch kiểm tra.")
            rows.append(dict(vals, company_id=self.env.company.id, checked_at=now, checked_by_id=actor.id,
                             product_id=(lot.product_id or schedule.product_id).id,
                             category_id=schedule.category_id.id, location_id=schedule.location_id.id,
                             due_at=schedule.next_due_at))
            if schedule:
                schedule._gs25_complete_occurrence(now, actor)
        visits = super().create(rows)
        visits.lot_id._gs25_mark_recheck_completed(actor)
        return visits
