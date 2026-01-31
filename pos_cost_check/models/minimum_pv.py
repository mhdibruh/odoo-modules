# -*- coding: utf-8 -*-
from odoo import fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    cost_pct = fields.Float(
        digits='Product Price',
        default=0.0,
    )


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    pos_cost_pct = fields.Float(
        string="Minimum PV %",
        related='pos_config_id.cost_pct',
        readonly=False,
        digits='Product Price',
        help="Minimum percentage to add to cost. Example: 5 means cost + 5%"
    )