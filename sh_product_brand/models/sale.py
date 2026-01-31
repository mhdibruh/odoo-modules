# -*- coding: utf-8 -*-
# Part of Softhealer Technologies.
from odoo import models, fields, api

class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    sh_brand_id = fields.Many2one(
        "sh.product.brand", string="Brand", related="product_id.sh_brand_id", store=True)


class SaleOrder(models.Model):
    _inherit = "sale.order"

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

    @api.depends('order_line.sh_brand_id')
    def _compute_sh_brand_id(self):
        for order in self:
            if order.order_line:
                brands = order.order_line.mapped('sh_brand_id').filtered(lambda b: b)
                order.sh_brand_id = brands[0] if brands else False
            else:
                order.sh_brand_id = False

    @api.depends('order_line.product_id', 'order_line.product_id.name')
    def _compute_sh_product_names(self):
        for order in self:
            if order.order_line:
                products = order.order_line.mapped('product_id.name')
                order.sh_product_names = ', '.join(filter(None, products)) if products else ''
            else:
                order.sh_product_names = ''


class SaleReport(models.Model):
    _inherit = "sale.report"

    sh_brand_id = fields.Many2one(
        "sh.product.brand", string="Brand", readonly=True)

    def _select_additional_fields(self):
        res = super()._select_additional_fields()
        res['sh_brand_id'] = "l.sh_brand_id"
        return res

    def _group_by_sale(self):
        res = super()._group_by_sale()
        res += """,
            l.sh_brand_id"""
        return res
