from odoo import api, models
from odoo.exceptions import AccessError


PRIVATE_MODELS = (
    "gs25.pos.sale.import", "gs25.replenishment.proposal", "gs25.date.check.record",
    "gs25.receiving.exception", "gs25.receiving.exception.line", "gs25.receiving.exception.event",
    "gs25.receiving.quality.line",
)


class GS25Attachment(models.Model):
    _inherit = "ir.attachment"

    def _gs25_private_documents(self):
        return self.sudo().filtered(lambda file: file.res_model in PRIVATE_MODELS
                                    or file._gs25_is_private_receiving_file()).with_env(self.env)

    def _gs25_is_private_receiving_file(self):
        return False

    def _check_access(self, operation):
        result = super()._check_access(operation)
        if self.env.su or operation != "read":
            return result
        denied = self.browse()
        for file in self._gs25_private_documents().sudo():
            parent = self.env[file.res_model].browse(file.res_id).exists()
            if not parent or not parent.has_access("read"):
                denied |= file.with_env(self.env)
        if denied:
            return (denied | result[0] if result else denied), lambda: AccessError(
                "Bạn không có quyền đọc tệp của chứng từ nguồn."
            )
        return result

    def _can_return_content(self, field_name=None, access_token=None):
        if self._gs25_private_documents():
            self.check_access("read")
            return False
        return super()._can_return_content(field_name=field_name, access_token=access_token)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            defaults = self.default_get(["res_model", "public", "access_token"])
            for vals in vals_list:
                document = dict(defaults, **vals)
                if document.get("res_model") in PRIVATE_MODELS and (
                    document.get("public") or document.get("access_token")
                ):
                    raise AccessError("Tệp hồ sơ GS25 chỉ được mở theo quyền của chứng từ nguồn.")
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and (
            self._gs25_private_documents() or vals.get("res_model") in PRIVATE_MODELS
        ):
            if vals.get("public") or vals.get("access_token"):
                raise AccessError("Không chia sẻ tệp hồ sơ GS25 bằng liên kết công khai.")
            for attachment in self._gs25_private_documents():
                if (("res_model" in vals and vals["res_model"] != attachment.res_model)
                        or ("res_id" in vals and vals["res_id"] != attachment.res_id)):
                    raise AccessError("Giữ tệp đã gắn trên chứng từ nguồn.")
        return super().write(vals)

    def generate_access_token(self):
        if self._gs25_private_documents():
            raise AccessError("Tệp hồ sơ GS25 chỉ được mở theo quyền của chứng từ nguồn.")
        return super().generate_access_token()


class GS25Message(models.Model):
    _inherit = "mail.message"

    def _check_access(self, operation):
        result = super()._check_access(operation)
        if self.env.su or not self:
            return result
        denied = self.browse()
        for message in self.sudo().filtered(lambda item: item.model in PRIVATE_MODELS and item.res_id):
            parent = self.env[message.model].browse(message.res_id).exists()
            if not parent or not parent.has_access("read"):
                denied |= message.with_env(self.env)
        if denied:
            return (denied | result[0] if result else denied), lambda: AccessError(
                "Bạn không có quyền mở trao đổi của hồ sơ nguồn."
            )
        return result


class GS25Thread(models.AbstractModel):
    _inherit = "mail.thread"

    def _notify_get_recipients(self, message, msg_vals=False, **kwargs):
        recipients = super()._notify_get_recipients(message, msg_vals=msg_vals, **kwargs)
        if self._name not in PRIVATE_MODELS or not self:
            return recipients
        self.ensure_one()
        company = self.company_id
        eligible = []
        for recipient in recipients:
            actor = self.env["res.users"].sudo().browse(recipient.get("uid")).exists()
            if (actor and actor.active and not actor.share and company in actor.company_ids
                    and self.with_user(actor).with_context(allowed_company_ids=company.ids).has_access("read")):
                eligible.append(recipient)
        return eligible
