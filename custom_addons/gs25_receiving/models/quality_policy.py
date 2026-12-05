from odoo import fields, models


class ReceivingExpiryPolicy(models.Model):
    _name = "gs25.receiving.expiry.policy"
    _description = "Ngưỡng hạn sử dụng khi tiếp nhận"
    _rec_name = "minimum_days"
    _check_company_auto = True

    company_id = fields.Many2one("res.company", string="Công ty", required=True, default=lambda self: self.env.company)
    product_id = fields.Many2one("product.product", string="Sản phẩm", check_company=True, ondelete="cascade")
    category_id = fields.Many2one("product.category", string="Nhóm sản phẩm", ondelete="cascade")
    minimum_days = fields.Integer(string="HSD tối thiểu (ngày)", required=True)

    _non_negative = models.Constraint("CHECK(minimum_days >= 0)", "Ngưỡng HSD không được âm.")
    _one_target = models.Constraint(
        "CHECK((product_id IS NOT NULL) <> (category_id IS NOT NULL))",
        "Chọn sản phẩm hoặc nhóm sản phẩm cho mỗi ngưỡng HSD.",
    )
    _unique_product = models.Constraint("UNIQUE(company_id, product_id)", "Sản phẩm đã có ngưỡng HSD.")
    _unique_category = models.Constraint("UNIQUE(company_id, category_id)", "Nhóm sản phẩm đã có ngưỡng HSD.")


class ProductProduct(models.Model):
    _inherit = "product.product"

    def _gs25_receiving_minimum_days(self, company):
        self.ensure_one()
        Policy = self.env["gs25.receiving.expiry.policy"].sudo()
        domain = [("company_id", "=", company.id)]
        policy = Policy.search(domain + [("product_id", "=", self.id)], limit=1)
        if policy:
            return policy.minimum_days
        category = self.categ_id
        while category:
            policy = Policy.search(domain + [("category_id", "=", category.id)], limit=1)
            if policy:
                return policy.minimum_days
            category = category.parent_id
        return 0


class ReceivingQualityReason(models.Model):
    _name = "gs25.receiving.quality.reason"
    _description = "Nguyên nhân không đạt chất lượng"

    name = fields.Char(string="Nguyên nhân", required=True, translate=True)
    active = fields.Boolean(default=True)
