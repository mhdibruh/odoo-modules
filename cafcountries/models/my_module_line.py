from odoo import models, fields, api


class MyModuleLine(models.Model):
    _name = 'my.module.line'
    _description = 'Line for My Module'

    model_id = fields.Many2one('my.module.model', string='Parent', ondelete='cascade', required=True)
    product_id = fields.Many2one('product.product', string='Product')
    quantity = fields.Float(string='Quantity', default=1.0)
    price = fields.Float(string='Unit Price', digits=(12, 2))
    subtotal = fields.Float(string='Subtotal', compute='_compute_subtotal', store=True)

    @api.depends('quantity', 'price')
    def _compute_subtotal(self):
        for rec in self:
            rec.subtotal = (rec.quantity or 0.0) * (rec.price or 0.0)
