# -*- coding: utf-8 -*-
from odoo import fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    force_print_receipt = fields.Boolean(
        string="Force Print Receipt",
        default=False,
        help="If enabled, receipt will always be printed even if user unselects it in POS session"
    )


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    pos_force_print_receipt = fields.Boolean(
        string="Force Print Receipt",
        related='pos_config_id.force_print_receipt',
        readonly=False,
        help="If enabled, receipt will always be printed even if user unselects it in POS session. Invoice will also be forced if selected in payment."
    )