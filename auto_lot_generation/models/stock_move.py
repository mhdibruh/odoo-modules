# -*- coding: utf-8 -*-

from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _generate_lot_serial_lines(self):
        """
        Generate move lines with lot/serial numbers for this move.
        Creates one move line per unit, each with qty_done = 1 and a unique lot/serial.
        Returns the number of lines created.
        """
        if not self.product_id or self.product_id.tracking == 'none':
            return 0
        
        # Get quantity to process (use product_uom_qty or reserved_availability)
        qty_to_process = self.product_uom_qty or self.reserved_availability
        if qty_to_process <= 0:
            return 0
        
        # Get product prefix for lot/serial naming
        # Create a temporary move line recordset to access helper methods
        temp_line = self.env['stock.move.line'].new({})
        prefix = temp_line._get_product_prefix(self.product_id)
        company = self.env.company
        
        # Get next sequence based on tracking type
        if self.product_id.tracking == 'serial':
            next_seq = temp_line._get_next_serial_sequence(
                self.product_id, prefix, company
            )
        else:  # lot
            next_seq = temp_line._get_next_lot_sequence(
                self.product_id, prefix, company
            )
        
        # Generate lot/serial names
        lot_names = []
        current_seq = next_seq
        
        for i in range(int(qty_to_process)):
            # Generate unique lot/serial name
            while True:
                lot_name = f"{prefix}-{current_seq:05d}"
                
                # Check if this lot name already exists
                existing = self.env['stock.lot'].search([
                    ('name', '=', lot_name),
                    ('product_id', '=', self.product_id.id),
                    ('company_id', '=', company.id),
                ], limit=1)
                
                if not existing:
                    lot_names.append(lot_name)
                    current_seq += 1
                    break
                else:
                    # If exists, try next number
                    current_seq += 1
        
        # Don't create lots yet - use lot_name field to store the name
        # Lots will be created automatically when picking is validated
        # Get or create move line values
        location_id = self.location_id.id
        location_dest_id = self.location_dest_id.id
        picking_id = self.picking_id.id if self.picking_id else False
        
        # Check existing move lines for this move to avoid duplicates
        existing_lines = self.move_line_ids
        existing_lot_names = set(existing_lines.mapped('lot_name'))
        
        # Create move lines (one per lot/serial) with lot_name instead of lot_id
        # This way lots will be created on validation
        lines_to_create = []
        for lot_name in lot_names:
            # Skip if this lot name already has a move line
            if lot_name in existing_lot_names:
                continue
            
            lines_to_create.append({
                'move_id': self.id,
                'product_id': self.product_id.id,
                'location_id': location_id,
                'location_dest_id': location_dest_id,
                'lot_name': lot_name,  # Use lot_name instead of lot_id
                'qty_done': 1.0,
                'product_uom_id': self.product_uom.id,
                'picking_id': picking_id,
            })
        
        # Batch create move lines
        if lines_to_create:
            self.env['stock.move.line'].create(lines_to_create)
            return len(lines_to_create)
        
        return 0
