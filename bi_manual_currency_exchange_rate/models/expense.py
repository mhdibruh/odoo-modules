# -*- coding: utf-8 -*-
# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

from datetime import timedelta
from functools import lru_cache

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.misc import get_lang
from odoo.osv import expression
from odoo.tools import float_is_zero, float_compare, float_round


class HrExpenseSheet(models.Model):
    _inherit ='hr.expense.sheet'
    
    expense_manual_currency_rate_active = fields.Boolean('Apply Manual Exchange')
    expense_manual_currency_rate = fields.Float('Rate', digits=(12, 6))
    expense_currency_id = fields.Many2one('res.currency','Currency ')

    company_currency_id = fields.Many2one('res.currency', string="Report Company Currency", related='company_id.currency_id')
    total_amount = fields.Monetary('Total Amount', currency_field='company_currency_id', compute='_compute_amount', store=True, tracking=True)
    untaxed_amount = fields.Monetary('Untaxed Amount', currency_field='company_currency_id', compute='_compute_amount', store=True)
    total_amount_taxes = fields.Monetary('Taxes', currency_field='company_currency_id', compute='_compute_amount', store=True)
    amount_residual = fields.Monetary(
        string="Amount Due", store=True,
        currency_field='company_currency_id',
        related='account_move_id.amount_residual')

    @api.depends('company_id.currency_id')
    def _compute_currency_id(self):
        for sheet in self:
            if not sheet.currency_id :
                sheet.currency_id = sheet.company_id.currency_id

    @api.constrains("expense_manual_currency_rate")
    def _check_sale_manual_currency_rate(self):
        for record in self:
            if record.expense_manual_currency_rate_active:
                if record.expense_manual_currency_rate == 0:
                    raise UserError(
                        _('Exchange Rate Field is required , Please fill that.'))
                is_inverted_rate = self.env['ir.config_parameter'].sudo().get_param("bi_manual_currency_exchange_rate.inverted_rate")
                if is_inverted_rate:
                    if record.expense_manual_currency_rate <1 :
                        raise UserError(_('Exchange Rate must be greater than or equal to 1 .'))
                

    @api.onchange('expense_manual_currency_rate_active', 'currency_id')
    def check_currency_id(self):
        if self.expense_manual_currency_rate_active:
            if self.currency_id == self.company_id.currency_id:
                self.expense_manual_currency_rate_active = False
                raise UserError(
                    _('Company currency and Expense currency same, You can not add manual Exchange rate for same currency.'))


    def _prepare_bill_vals(self):
        vals = super()._prepare_bill_vals()
        if 'line_ids' in vals:
            for command, _, data_dict in vals.get('line_ids'):
                if 'price_unit' in data_dict:  # Check if 'price_unit' exists in the dictionary
                    is_inverted_rate = self.env['ir.config_parameter'].sudo().get_param("bi_manual_currency_exchange_rate.inverted_rate")
                    if is_inverted_rate:
                        data_dict['price_unit'] = data_dict['price_unit'] / self.expense_manual_currency_rate if self.expense_manual_currency_rate_active else data_dict['price_unit']
                    else:
                        data_dict['price_unit'] = data_dict['price_unit'] * self.expense_manual_currency_rate if self.expense_manual_currency_rate_active else data_dict['price_unit']
            if self.expense_manual_currency_rate_active:
                vals['manual_currency_rate_active'] = self.expense_manual_currency_rate_active
                vals['manual_currency_rate'] = self.expense_manual_currency_rate
        return vals

