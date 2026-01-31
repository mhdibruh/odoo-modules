# -*- coding: utf-8 -*-
from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    bypass_pos_cost_check = fields.Boolean(
        string='Bypass POS Cost Check',
        default=False,
        help='If checked, this user will be able to validate POS orders even if the selling price is below the minimum allowed price (cost + percentage).'
    )
