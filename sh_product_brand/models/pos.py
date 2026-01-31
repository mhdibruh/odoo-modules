# -*- coding: utf-8 -*-
# Part of Softhealer Technologies.

from odoo import models, fields, api


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    sh_brand_id = fields.Many2one(
        "sh.product.brand", string="Brand", related="product_id.sh_brand_id", store=True)

    sh_product_margin = fields.Float(
        string="Product Margin %",
        compute="_compute_sh_product_margin",
        store=True,
        help="Product margin"
    )

    @api.depends('product_id', 'price_unit', 'product_id.standard_price')
    def _compute_sh_product_margin(self):
        for line in self:
            if line.price_unit and line.product_id and line.product_id.standard_price:
                line.sh_product_margin = (line.price_unit - line.product_id.standard_price) / line.product_id.standard_price * 100.0
            else:
                line.sh_product_margin = 0.0
    
class PosOrder(models.Model):
    _inherit = "pos.order"

    sh_brand_id = fields.Many2one(
        "sh.product.brand",
        string="Brand",
        compute="_compute_sh_brand_id",
        store=True,
        help="First brand from order lines (for grouping)"
    )
    
    sh_product_names = fields.Char(
        string="Products",
        compute="_compute_sh_product_names",
        store=True,
        help="Products from order lines"
    )

    @api.depends('lines.sh_brand_id')
    def _compute_sh_brand_id(self):
        for order in self:
            if order.lines:
                brands = order.lines.mapped('sh_brand_id').filtered(lambda b: b)
                order.sh_brand_id = brands[0] if brands else False
            else:
                order.sh_brand_id = False

    @api.depends('lines.product_id', 'lines.product_id.name')
    def _compute_sh_product_names(self):
        for order in self:
            if order.lines:
                products = order.lines.mapped('product_id.name')
                order.sh_product_names = ', '.join(filter(None, products)) if products else ''
            else:
                order.sh_product_names = ''
    



class PosConfig(models.Model):
    _inherit = "pos.config"

    # Removed invalid related field to non‑existing company_id.sh_brand_id
    # If you need a brand on POS config, first add sh_brand_id on res.company.

class ReportPosOrder(models.Model):
    _inherit = "report.pos.order"

    sh_brand_id = fields.Many2one(
        "sh.product.brand", string="Brand", readonly=True)

    def _select(self):
        res = super()._select()
        res += """,
            l.sh_brand_id AS sh_brand_id"""
        return res

    def _group_by(self):
        res = super()._group_by()
        res += """,
            l.sh_brand_id"""
        return res

