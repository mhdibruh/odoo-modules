from odoo import api, fields, models
from odoo.tools.float_utils import float_is_zero, float_round


class ProductTemplate(models.Model):
    _inherit = "product.template"

    sh_product_margin = fields.Float(
        string="Product Margin %",
        compute="_compute_sh_product_margin_cost",
        store=True,
        readonly=True,
        digits=(16, 2),
        help="Product margin: (Sale Price - Cost) / Cost * 100"
    )

    @api.depends("list_price", "standard_price")
    def _compute_sh_product_margin_cost(self):
        """Compute margin percentage: (list_price - cost) / cost * 100
        Optimized for bulk operations with 70k+ records."""
        rounding = self.env.company.currency_id.rounding
        for product in self:
            cost = product.standard_price or 0.0
            if float_is_zero(cost, precision_rounding=rounding):
                product.sh_product_margin = 0.0
            else:
                margin = ((product.list_price or 0.0) - cost) / cost * 100.0
                product.sh_product_margin = float_round(margin, precision_digits=2)


class ProductProduct(models.Model):
    _inherit = "product.product"

    sh_product_margin = fields.Float(
        string="Product Margin %",
        related="product_tmpl_id.sh_product_margin",
        store=True,
        readonly=True,
        digits=(16, 2),
        help="Product margin: (Sale Price - Cost) / Cost * 100"
    )

