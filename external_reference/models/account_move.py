# -*- coding: utf-8 -*-

from odoo import models, fields, api


class AccountMove(models.Model):
    _inherit = 'account.move'

    reference_externe = fields.Char(
        string='Référence Externe',
        help='Référence externe pour cette facture',
        index=True,
    )

    @api.onchange('invoice_origin')
    def _onchange_invoice_origin(self):
        """Copy reference_externe from sale order when invoice origin changes"""
        if self.invoice_origin and self.move_type in ('out_invoice', 'out_refund'):
            sale_order = self.env['sale.order'].search([
                ('name', '=', self.invoice_origin)
            ], limit=1)
            
            if sale_order and sale_order.reference_externe:
                self.reference_externe = sale_order.reference_externe
