# -*- coding: utf-8 -*-
from odoo import models


class PosSession(models.Model):
    _inherit = 'pos.session'

    def _get_pos_ui_pos_config(self, params):
        config = super()._get_pos_ui_pos_config(params)
        config['cost_pct'] = self.config_id.cost_pct or 0.0
        # Pass current user's bypass permission
        current_user = self.env.user
        config['user_bypass_pos_cost_check'] = current_user.bypass_pos_cost_check if current_user else False
        return config