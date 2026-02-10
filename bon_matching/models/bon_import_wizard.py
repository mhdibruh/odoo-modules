# -*- coding: utf-8 -*-

import base64
import io
from odoo import models, fields, api
from odoo.exceptions import UserError


class BonImportWizard(models.TransientModel):
    _name = 'bon.import.wizard'
    _description = 'BON Import Wizard'

    file = fields.Binary(string='Excel File', required=True)
    filename = fields.Char(string='Filename')
    bon_id = fields.Many2one('bon.matching', string='BON', required=True)

    def action_import(self):
        """Import Excel file and match with sales orders"""
        self.ensure_one()
        
        if not self.file:
            raise UserError('Please upload a file first.')
        
        try:
            import openpyxl
        except ImportError:
            raise UserError('The openpyxl Python library is required. Please install it: pip install openpyxl')
        
        # Decode the file
        file_content = base64.b64decode(self.file)
        workbook = openpyxl.load_workbook(io.BytesIO(file_content), data_only=True)
        sheet = workbook.active
        
        # Clear existing imported lines for this BON
        self.bon_id.imported_line_ids.unlink()
        
        # Read Excel data (skip header row)
        ImportedLine = self.env['bon.imported.line']
        sequence = 10
        
        for row_idx, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            if not any(row):  # Skip empty rows
                continue
            
            # Adjust column mapping based on your Excel structure
            external_ref = str(row[0]) if row[0] else ''
            
            vals = {
                'bon_id': self.bon_id.id,
                'sequence': sequence,
                'external_reference': external_ref,
                'column_1': str(row[1]) if len(row) > 1 and row[1] else '',
                'column_2': str(row[2]) if len(row) > 2 and row[2] else '',
                'column_3': str(row[3]) if len(row) > 3 and row[3] else '',
                'column_4': str(row[4]) if len(row) > 4 and row[4] else '',
                'column_5': str(row[5]) if len(row) > 5 and row[5] else '',
                'data': str(row),
            }
            
            ImportedLine.create(vals)
            sequence += 10
        
        # Auto-match sales orders based on external reference
        self._auto_match_orders()
        
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
    
    def _auto_match_orders(self):
        """Match sales orders with imported lines based on external reference"""
        self.ensure_one()
        
        # Get all imported lines with external reference
        imported_lines = self.bon_id.imported_line_ids.filtered('external_reference')
        
        for line in imported_lines:
            # Find matching sale order
            matching_order = self.env['sale.order'].search([
                ('external_reference', '=', line.external_reference),
                ('bon_id', '=', False)
            ], limit=1)
            
            if matching_order:
                matching_order.write({'bon_id': self.bon_id.id})
