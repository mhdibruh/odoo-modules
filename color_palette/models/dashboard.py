from odoo import models, fields

class CAFDashboard(models.Model):
    """Simple dashboard model"""
    _name = 'caf.dashboard'
    _description = 'CAF Dashboard'
    
    # REMOVE THIS LINE: _auto = False
    # If you want it to be transient (doesn't store data), use:
    _transient = True
    
    name = fields.Char(string='Dashboard', default='CAF Dashboard')
    
    def action_refresh_dashboard(self):
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
    
    def action_quick_add_tournament(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Add Tournament',
            'res_model': 'caf.tournament',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_name': 'New Tournament'},
        }
    
    def action_quick_add_group(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Add Group',
            'res_model': 'caf.group',
            'view_mode': 'form',
            'target': 'new',
        }