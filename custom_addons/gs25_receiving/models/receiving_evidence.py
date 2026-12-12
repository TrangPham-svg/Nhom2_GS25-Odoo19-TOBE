from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError


QUALITY = "gs25.receiving.quality.line"
CASE = "gs25.receiving.exception"


class ReceivingAttachment(models.Model):
    _inherit = "ir.attachment"

    gs25_count_video = fields.Boolean(copy=False, readonly=True)
    gs25_quality_evidence = fields.Boolean(copy=False, readonly=True)

    def _gs25_is_private_receiving_file(self):
        return self.gs25_count_video or self.gs25_quality_evidence or super()._gs25_is_private_receiving_file()

    def _check_access(self, operation):
        result = super()._check_access(operation)
        if operation != "read" or self.env.su or self.env.user.has_group("gs25_receiving.group_receiving_user"):
            return result
        private = self.sudo().filtered(
            lambda file: file.gs25_count_video and file.res_model == "stock.picking"
        ).with_env(self.env)
        if not private:
            return result
        denied = private | result[0] if result else private
        return denied, lambda: AccessError("Video của chuyến chỉ được xem theo quyền hồ sơ tiếp nhận.")

    def _gs25_video_type(self):
        self.ensure_one()
        self.check_access("read")
        if self.type != "binary" or self.public or self.access_token or not self.file_size:
            return False
        if self.store_fname:
            try:
                with open(self._full_path(self.store_fname), "rb") as video:
                    header = video.read(4096)
            except OSError:
                return False
        else:
            header = self.raw[:4096]
        if (header.startswith(b"\x1a\x45\xdf\xa3") and b"\x42\x82\x84webm" in header
                and b"\x16\x54\xae\x6b" in header):
            return "video/webm"
        if header[4:8] == b"ftyp":
            if header[8:12] == b"qt  ":
                return "video/quicktime"
            if header[8:12] in (b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"dash"):
                return "video/mp4"
        return False

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            defaults = self.default_get([
                "res_model", "res_id", "public", "access_token", "gs25_count_video", "gs25_quality_evidence",
            ])
            for values in vals_list:
                target = dict(defaults, **values)
                if target.get("gs25_count_video") or target.get("gs25_quality_evidence"):
                    raise AccessError("Chỉ ghi video kiểm đếm qua thao tác tiếp nhận hoặc gửi hồ sơ.")
                if target.get("res_model") == QUALITY:
                    line = self.env[QUALITY].browse(target.get("res_id")).exists()
                    if not line or target.get("public") or target.get("access_token"):
                        raise AccessError("Tệp QC phải là tệp riêng của dòng kiểm tra đã lưu.")
                    line.check_access("write")
                    line.picking_id._gs25_lock_receiving()
                    line.invalidate_recordset()
                    if not line._gs25_is_open():
                        raise ValidationError("Lần kiểm tra chất lượng đã khóa.")
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and (
            {"gs25_count_video", "gs25_quality_evidence"}.intersection(vals) or vals.get("res_model") == QUALITY
            or self.sudo().filtered(lambda file: file.gs25_count_video or file.gs25_quality_evidence
                                    or file.res_model == QUALITY)
        ):
            raise AccessError("Tệp minh chứng đã lưu được giữ nguyên để truy xuất. Hãy tải tệp mới.")
        return super().write(vals)

    def unlink(self):
        if not self.env.su and self.sudo().filtered(lambda file: file.gs25_count_video or file.gs25_quality_evidence
                                                   or file.res_model == QUALITY):
            raise AccessError("Không xóa tệp minh chứng đã lưu của Receiving.")
        return super().unlink()


class ReceivingPickingEvidence(models.Model):
    _inherit = "stock.picking"

    gs25_count_video_ids = fields.Many2many(
        "ir.attachment", "gs25_picking_count_video_rel", "picking_id", "attachment_id",
        readonly=True, copy=False, string="Video kiểm đếm",
    )
    gs25_can_add_count_video = fields.Boolean(compute="_compute_gs25_can_add_count_video")
    gs25_count_progress = fields.Char(compute="_compute_gs25_count_progress", string="Tiến độ kiểm đếm")

    @api.depends("gs25_received_by", "gs25_count_state", "gs25_exception_ids.state", "state")
    @api.depends_context("uid")
    def _compute_gs25_can_add_count_video(self):
        for picking in self:
            picking.gs25_can_add_count_video = (
                picking.gs25_received_by == self.env.user and picking._gs25_can_add_count_video()
            )

    @api.depends("gs25_count_line_ids.is_counted", "gs25_count_line_ids.revision", "gs25_count_revision")
    @api.depends_context("uid")
    def _compute_gs25_count_progress(self):
        can_count = self.env.user.has_group("gs25_receiving.group_receiving_user")
        for picking in self:
            lines = picking._gs25_current_count() if can_count and picking.gs25_receipt_scope else False
            picking.gs25_count_progress = (
                "%s/%s dòng đã kiểm đếm · Lần %s"
                % (len(lines.filtered("is_counted")), len(lines), picking.gs25_count_revision)
                if lines else False
            )

    def _gs25_receiving_protected_fields(self):
        return super()._gs25_receiving_protected_fields() | {"gs25_count_video_ids"}

    def action_gs25_add_count_video(self):
        self.ensure_one()
        self._gs25_lock_receiving(allow_posted=True)
        if not self.gs25_received_at or not self._gs25_can_add_count_video():
            raise ValidationError("Chỉ bổ sung video cho chuyến đã tiếp nhận và còn kiểm đếm hoặc có hồ sơ SL đang mở.")
        wizard = self.env["gs25.receiving.operation"].create({
            "picking_id": self.id, "operation": "count_video",
        })
        return {"type": "ir.actions.act_window", "name": "Thêm video kiểm đếm",
                "res_model": wizard._name, "res_id": wizard.id, "view_mode": "form", "target": "new"}

    def _gs25_can_add_count_video(self):
        return (self.state != "cancel" and self.gs25_received_by == self.env.user and (
            self.gs25_count_state != "confirmed" or any(
                case.kind == "sl" and case.state in ("draft", "supplement")
                for case in self.gs25_exception_ids
            )
        ))

    def _gs25_add_count_video(self, wizard):
        self.ensure_one()
        self._gs25_lock_receiving(allow_posted=True)
        if not self.gs25_received_at or not self._gs25_can_add_count_video():
            raise ValidationError("Chuyến này không còn mở để bổ sung video kiểm đếm.")
        attachments = wizard.attachment_ids
        attachments.check_access("read")
        if not attachments or any(
            file.res_model != wizard._name or file.res_id != wizard.id or file.create_uid != self.env.user
            for file in attachments
        ):
            raise AccessError("Chỉ chọn video vừa tải lên trong thao tác của chuyến này.")
        for file in attachments:
            mimetype = file._gs25_video_type()
            if not mimetype:
                raise ValidationError("Chọn video kiểm đếm có nội dung MP4, MOV hoặc WebM hợp lệ.")
            file.sudo().write({"res_model": self._name, "res_id": self.id,
                               "gs25_count_video": True, "mimetype": mimetype})
        self._gs25_write_receipt({"gs25_count_video_ids": [Command.link(file.id) for file in attachments]})
        self._gs25_receiving_log("Đã lưu video kiểm đếm cho chuyến tiếp nhận.")


class ReceivingExceptionEvidence(models.Model):
    _inherit = CASE

    gs25_submitted_video_ids = fields.Many2many(
        "ir.attachment", "gs25_exception_count_video_rel", "exception_id", "attachment_id",
        readonly=True, copy=False, string="Video kiểm đếm đã gửi",
    )
    gs25_submitted_qc_ids = fields.Many2many(
        "ir.attachment", "gs25_exception_qc_evidence_rel", "exception_id", "attachment_id",
        readonly=True, copy=False, string="Minh chứng QC đã gửi",
    )

    def _gs25_validate_submission(self):
        super()._gs25_validate_submission()
        if self.kind == "kd":
            qualities = self._gs25_current_lines().quality_line_id
            files = qualities.evidence_ids.filtered(
                lambda file: file.res_model == QUALITY and file.res_id in qualities.ids
                and not file.public and not file.access_token and file.type == "binary"
            )
            files.check_access("read")
            if files:
                files.sudo().write({"res_model": self._name, "res_id": self.id, "gs25_quality_evidence": True})
                self._gs25_update({"gs25_submitted_qc_ids": [Command.link(file.id) for file in files]})
            return
        lines = self._gs25_current_lines()
        candidates = self.picking_id.gs25_count_video_ids | self.picking_id.gs25_receipt_attachment_ids
        candidates |= self.gs25_submitted_video_ids | lines.evidence_ids
        videos = self.env["ir.attachment"]
        for file in candidates:
            if not file.has_access("read"):
                continue
            scope_ok = (
                (file.res_model == "stock.picking" and file.res_id == self.picking_id.id)
                or (file.res_model == CASE and file.res_id == self.id)
                or (file.res_model == lines._name and file.res_id in lines.ids)
            )
            mimetype = file._gs25_video_type() if scope_ok else False
            if mimetype:
                file.sudo().write({"res_model": self._name, "res_id": self.id,
                                   "gs25_count_video": True, "mimetype": mimetype})
                videos |= file
        if not videos:
            raise ValidationError(
                "Cần video kiểm đếm trước khi gửi hồ sơ SL. Tải MP4, MOV hoặc WebM trên phiếu nhận "
                "hoặc bổ sung trên dòng hồ sơ hiện hành. Có thể lưu nháp và gửi sau."
            )
        self._gs25_update({"gs25_submitted_video_ids": [Command.link(file.id) for file in videos]})
