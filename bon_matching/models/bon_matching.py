# -*- coding: utf-8 -*-

from odoo import models, fields, api


class BonMatching(models.Model):
    _name = 'bon.matching'
    _description = 'BON Matching'
    _order = 'name'

    name = fields.Char(string='BON Reference', required=True, index=True)
    order_ids = fields.One2many('sale.order', 'bon_id', string='Sales Orders')
    order_count = fields.Integer(string='Order Count', compute='_compute_order_count', store=True)
    imported_line_ids = fields.One2many('bon.imported.line', 'bon_id', string='Imported Lines')
    imported_count = fields.Integer(string='Imported Count', compute='_compute_imported_count', store=True)
    
    @api.depends('order_ids')
    def _compute_order_count(self):
        for record in self:
            record.order_count = len(record.order_ids)
    
    @api.depends('imported_line_ids')
    def _compute_imported_count(self):
        for record in self:
            record.imported_count = len(record.imported_line_ids)


class BonImportedLine(models.Model):
    _name = 'bon.imported.line'
    _description = 'Imported BON Line'
    _order = 'sequence, id'

    sequence = fields.Integer(string='Sequence', default=10)
    bon_id = fields.Many2one('bon.matching', string='BON', required=True, ondelete='cascade', index=True)
    external_reference = fields.Char(string='External Reference', index=True)
    data = fields.Text(string='Raw Data')
    # Add fields based on your Excel structure
    column_1 = fields.Char(string='Column 1')
    column_2 = fields.Char(string='Column 2')
    column_3 = fields.Char(string='Column 3')
    column_4 = fields.Char(string='Column 4')
    column_5 = fields.Char(string='Column 5')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    bon_id = fields.Many2one('bon.matching', string='BON', index=True)
    external_reference = fields.Char(string='External Reference', index=True, help='Reference for matching with imported data')
