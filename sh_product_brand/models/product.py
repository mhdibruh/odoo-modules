# -*- coding: utf-8 -*-
# Part of Softhealer Technologies.

from odoo import models, fields, api


class ShProductTemplate(models.Model):
    _inherit = "product.template"

    sh_brand_id = fields.Many2one("sh.product.brand", string="Brand")

    sh_margin_percent = fields.Float(
        string="Margin (%)",
        compute="_compute_sh_margin_percent",
        store=True,
        help="Margin percentage based on sales price and cost",
    )

    @api.depends("list_price", "standard_price")
    def _compute_sh_margin_percent(self):
        for product in self:
            if product.list_price:
                product.sh_margin_percent = (
                    (product.list_price - product.standard_price)
                    / product.standard_price
                    * 100.0
                )
            else:
                product.sh_margin_percent = 0.0
