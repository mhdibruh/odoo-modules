from odoo import models, fields, api, _


class InterWarehouseConfirmConfigWizard(models.TransientModel):
    _name = 'inter.warehouse.confirm.config.wizard'
    _description = 'Configuration des délais de confirmation des transferts inter-entrepôts'

    line_ids = fields.One2many(
        'inter.warehouse.confirm.config.wizard.line',
        'wizard_id',
        string='Paramètres par entrepôt',
    )

    @api.model
    def default_get(self, fields_list):
        """Pre-fill one line per warehouse with current delay."""
        res = super().default_get(fields_list)
        Warehouse = self.env['stock.warehouse'].sudo()
        # Only warehouses of the currently selected company
        warehouses = Warehouse.search([('company_id', '=', self.env.company.id)])
        lines_vals = []
        for wh in warehouses:
            lines_vals.append((0, 0, {
                'warehouse_id': wh.id,
                'auto_confirm_delay_hours': wh.iwt_auto_confirm_delay_hours,
            }))
        res['line_ids'] = lines_vals
        return res

    def action_apply(self):
        """Apply configuration: write delay back to warehouses."""
        self.ensure_one()
        for line in self.line_ids:
            if line.warehouse_id:
                line.warehouse_id.iwt_auto_confirm_delay_hours = line.auto_confirm_delay_hours
        return {'type': 'ir.actions.act_window_close'}


class InterWarehouseConfirmConfigWizardLine(models.TransientModel):
    _name = 'inter.warehouse.confirm.config.wizard.line'
    _description = 'Ligne de configuration des délais de confirmation IWT par entrepôt'

    wizard_id = fields.Many2one(
        'inter.warehouse.confirm.config.wizard',
        string='Wizard',
        ondelete='cascade',
    )
    warehouse_id = fields.Many2one(
        'stock.warehouse',
        string='Entrepôt',
        required=True,
    )
    auto_confirm_delay_hours = fields.Float(
        string="Heure de confirmation automatique",
        help=(
            "Heure de la journée (format HH:MM, ex: 14:00). "
            "À partir de cette heure, les transferts inter-entrepôts en brouillon pour cet entrepôt "
            "seront automatiquement confirmés (En attente)."
        ),
    )

