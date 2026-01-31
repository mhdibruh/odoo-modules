from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class MyWizard(models.TransientModel):
    _name = 'my.module.wizard'
    _description = 'My Custom Wizard'
    
    # Selection for wizard type
    wizard_type = fields.Selection([
        ('action', 'Perform Action'),
        ('report', 'Generate Report'),
        ('update', 'Update Records'),
    ], string='Wizard Type', default='action', required=True)
    
    # Many2one relation (to original records)
    record_id = fields.Many2one('my.module.model', string='Record')
    
    # Many2many for batch operations
    record_ids = fields.Many2many(
        'my.module.model', 
        string='Records',
        default=lambda self: self._default_record_ids()
    )
    
    # Input fields
    name = fields.Char(string='Name', required=True)
    amount = fields.Float(string='Amount', digits=(6, 2))
    date_from = fields.Date(string='From Date', required=True)
    date_to = fields.Date(string='To Date', required=True, 
                         default=fields.Date.today)
    
    # Boolean flags
    include_inactive = fields.Boolean(string='Include Inactive')
    send_email = fields.Boolean(string='Send Email Notification')
    
    # Computed fields
    record_count = fields.Integer(
        string='Selected Records', 
        compute='_compute_record_count'
    )
    
    # Default values
    @api.model
    def _default_record_ids(self):
        """Default selected records from context"""
        active_ids = self.env.context.get('active_ids', [])
        return [(6, 0, active_ids)]
    
    # Computed methods
    @api.depends('record_ids')
    def _compute_record_count(self):
        for wizard in self:
            wizard.record_count = len(wizard.record_ids)
    
    # Constraints
    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for wizard in self:
            if wizard.date_from and wizard.date_to:
                if wizard.date_from > wizard.date_to:
                    raise ValidationError(
                        _("From Date must be before To Date!")
                    )
    
    # Onchange methods
    @api.onchange('wizard_type')
    def _onchange_wizard_type(self):
        """Show/hide fields based on wizard type"""
        if self.wizard_type == 'report':
            self.send_email = True
        else:
            self.send_email = False
    
    # Action methods (called by buttons)
    def action_confirm(self):
        """Main wizard action"""
        self.ensure_one()
        
        # Process records
        records = self.record_ids or self.env['my.module.model'].search([])
        
        if not records:
            raise UserError(_("No records selected!"))
        
        # Example: Update all selected records
        records.write({
            'amount': self.amount,
            'state': 'confirmed',
        })
        
        # Return action or show message
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'my.module.model',
            'view_mode': 'tree,form',
            'target': 'current',
            'context': {'create': False},
        }
    
    def action_generate_report(self):
        """Generate report wizard action"""
        self.ensure_one()
        
        # Generate report data
        report_data = {
            'name': self.name,
            'date_from': self.date_from,
            'date_to': self.date_to,
            'records': self.record_ids.ids,
        }
        
        # Print PDF report for selected records (report defined in this module)
        return self.env.ref('cafcountries.action_report_my_model').report_action(
            self.record_ids, 
            data=report_data
        )
    
    def action_cancel(self):
        """Cancel wizard - close window"""
        return {'type': 'ir.actions.act_window_close'}