# -*- coding: utf-8 -*-

from odoo import models, fields, api
from odoo.exceptions import UserError


class DashboardWidget(models.Model):
    _name = 'dashboard.widget'
    _description = 'Dashboard Widget'
    _order = 'sequence, id'

    name = fields.Char(string='Widget Name', required=True)
    widget_type = fields.Selection([
        ('kpi', 'KPI Tile'),
        ('chart', 'Chart'),
        ('table', 'Table'),
        ('list', 'List View'),
    ], string='Widget Type', required=True, default='kpi')
    
    # KPI Fields
    kpi_layout = fields.Selection([
        ('layout_1', 'Layout 1 - Simple Number'),
        ('layout_2', 'Layout 2 - List View Grouped'),
        ('layout_3', 'Layout 3 - Previous vs Current'),
        ('layout_4', 'Layout 4 - Sum with Count'),
        ('layout_5', 'Layout 5 - List View Un-Grouped'),
        ('layout_6', 'Layout 6 - List View Compact'),
        ('layout_7', 'Layout 7 - List View Detailed'),
    ], string='KPI Layout')
    kpi_value = fields.Float(string='KPI Value', compute='_compute_kpi_value', store=False)
    kpi_target = fields.Float(string='Target Value')
    kpi_previous = fields.Float(string='Previous Value', compute='_compute_kpi_value', store=False)
    kpi_sum = fields.Float(string='Sum Value', compute='_compute_kpi_value', store=False)
    kpi_count = fields.Integer(string='Count Value', compute='_compute_kpi_value', store=False)
    kpi_average = fields.Float(string='Average Value', compute='_compute_kpi_value', store=False)
    
    # Chart Fields
    chart_type = fields.Selection([
        ('bar', 'Bar Chart'),
        ('line', 'Line Chart'),
        ('pie', 'Pie Chart'),
        ('doughnut', 'Doughnut Chart'),
        ('area', 'Area Chart'),
        ('polar', 'Polar Area'),
        ('horizontal_bar', 'Horizontal Bar'),
        ('horizontal_bar_subgroup', 'Horizontal Bar (Sub-group)'),
        ('funnel', 'Funnel Chart'),
        ('semi_circle_pie', 'Semi Circle Pie Chart'),
    ], string='Chart Type')
    chart_data = fields.Text(string='Chart Data (JSON)', default='{}')
    
    # Table Fields
    table_model = fields.Char(string='Model Name')
    table_domain = fields.Char(string='Domain', default='[]')
    table_fields = fields.Char(string='Fields to Display', default='[]')
    table_group_by = fields.Char(string='Group By', default='')
    
    # Common Fields
    model_id = fields.Many2one('ir.model', string='Model')
    domain = fields.Char(string='Domain', default='[]')
    sequence = fields.Integer(string='Sequence', default=10)
    active = fields.Boolean(string='Active', default=True)
    dashboard_id = fields.Many2one('dashboard.dashboard', string='Dashboard')
    
    @api.depends('model_id', 'domain')
    def _compute_kpi_value(self):
        for widget in self:
            if widget.model_id and widget.domain:
                try:
                    model = self.env[widget.model_id.model]
                    domain = eval(widget.domain) if isinstance(widget.domain, str) else widget.domain
                    records = model.search(domain)
                    
                    if widget.widget_type == 'kpi':
                        widget.kpi_value = len(records)
                        widget.kpi_count = len(records)
                        if records:
                            # Calculate sum if numeric field exists
                            numeric_fields = [f for f in records._fields.values() 
                                            if f.type in ('float', 'integer', 'monetary')]
                            if numeric_fields:
                                field_name = numeric_fields[0].name
                                widget.kpi_sum = sum(records.mapped(field_name))
                                widget.kpi_average = widget.kpi_sum / len(records) if len(records) > 0 else 0
                except Exception:
                    widget.kpi_value = 0
                    widget.kpi_sum = 0
                    widget.kpi_count = 0
                    widget.kpi_average = 0
            else:
                widget.kpi_value = 0
                widget.kpi_sum = 0
                widget.kpi_count = 0
                widget.kpi_average = 0


class DashboardDashboard(models.Model):
    _name = 'dashboard.dashboard'
    _description = 'Dashboard'
    _order = 'sequence, id'

    name = fields.Char(string='Dashboard Name', required=True)
    sequence = fields.Integer(string='Sequence', default=10)
    active = fields.Boolean(string='Active', default=True)
    widget_ids = fields.One2many('dashboard.widget', 'dashboard_id', string='Widgets')
    user_ids = fields.Many2many('res.users', string='Allowed Users')
    group_ids = fields.Many2many('res.groups', string='Allowed Groups')

    def toggle_active(self):
        """Toggle active status"""
        for record in self:
            record.active = not record.active
        return True
