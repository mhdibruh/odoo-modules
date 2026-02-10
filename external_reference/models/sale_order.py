# -*- coding: utf-8 -*-

from odoo import models, fields, api


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    reference_externe = fields.Char(
        string='Référence Externe',
        help='Référence externe pour cette commande',
        copy=True,
        index=True,
    )

    def _prepare_invoice(self):
        """Override to include reference_externe in invoice values"""
        invoice_vals = super(SaleOrder, self)._prepare_invoice()
        if self.reference_externe:
            invoice_vals['reference_externe'] = self.reference_externe
        return invoice_vals
