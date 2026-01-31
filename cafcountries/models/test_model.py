from odoo import models, fields, api
from odoo.exceptions import ValidationError

class MyModel(models.Model):
    _name = 'my.module.model'
    _description = 'My Custom Model'
    _order = 'name asc'  # Default sorting
    
    # Fields
    name = fields.Char(string='Name', required=True)
    active = fields.Boolean(string='Active', default=True)
    date = fields.Date(string='Date', default=fields.Date.today)
    amount = fields.Float(string='Amount', digits=(6, 2))
    
    # Selection field
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], string='Status', default='draft')
    
    # Relations
    partner_id = fields.Many2one('res.partner', string='Customer')
    line_ids = fields.One2many('my.module.line', 'model_id', string='Lines')
    
    # Computed field
    total = fields.Float(string='Total', compute='_compute_total', store=True)
    note = fields.Text(string='Notes')
    
    @api.depends('line_ids.subtotal')
    def _compute_total(self):
        for record in self:
            record.total = sum(record.line_ids.mapped('subtotal'))
    
    # Constraints
    @api.constrains('amount')
    def _check_amount(self):
        for record in self:
            if record.amount < 0:
                raise ValidationError("Amount cannot be negative!")
    
    # Actions/Buttons
    def action_confirm(self):
        self.write({'state': 'confirmed'})
    
    def action_done(self):
        self.write({'state': 'done'})