# -*- coding: utf-8 -*-

from odoo import models, api

class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def action_generate_auto_lot_serial(self):
        """
        Action method to generate lot/serial numbers for all move lines in the picking
        that require lot/serial generation.
        """
        # Validate picking type and state
        if self.picking_type_code != 'incoming':
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Invalid Operation',
                    'message': 'This function is only available for incoming pickings.',
                    'type': 'warning',
                    'sticky': False,
                }
            }
        
        if self.state not in ['draft', 'assigned', 'done']:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Invalid State',
                    'message': 'This function is only available when the picking is in Draft, Assigned or Done state.',
                    'type': 'warning',
                    'sticky': False,
                }
            }
        
        # Get all moves (not move lines) that need lot/serial generation
        # We'll create move lines for each unit
        moves = self.move_ids.filtered(
            lambda m: m.product_id 
            and m.product_id.tracking != 'none'
            and m.state not in ['done', 'cancel']
        )
        
        if not moves:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'No Moves to Process',
                    'message': 'No moves found that require lot/serial generation. Make sure products require tracking.',
                    'type': 'warning',
                    'sticky': False,
                }
            }
        
        # Process moves to create individual move lines with lots
        total_lines_created = 0
        for move in moves:
            lines_created = move._generate_lot_serial_lines()
            total_lines_created += lines_created
        
        if total_lines_created == 0:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'No Lines Created',
                    'message': 'No move lines were created. Please check that moves have quantity.',
                    'type': 'warning',
                    'sticky': False,
                }
            }
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Success',
                'message': f'Generated {total_lines_created} lot/serial number(s) and created move lines.',
                'type': 'success',
                'sticky': False,
            }
        }
