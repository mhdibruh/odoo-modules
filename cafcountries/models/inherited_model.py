from odoo import models, fields

class ResPartnerInherit(models.Model):
    _inherit = 'res.partner'  # Inherit existing model
    
    custom_field = fields.Char(string='Custom Field')
    is_vip = fields.Boolean(string='VIP Customer')