# -*- coding: utf-8 -*-

from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    def action_generate_auto_lot_serial(self):
        """
        Action method to generate lot/serial numbers for selected move lines.
        Can be called from a button in the UI.
        """
        lines_to_process = self.filtered(lambda l: l._should_generate_lot())
        if not lines_to_process:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'No Lines to Process',
                    'message': 'No lines found that require lot/serial generation. Make sure lines have quantity done and products require tracking.',
                    'type': 'warning',
                    'sticky': False,
                }
            }
        
        lines_to_process._auto_generate_lot_serial()
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Success',
                'message': f'Generated lot/serial numbers for {len(lines_to_process)} line(s).',
                'type': 'success',
                'sticky': False,
            }
        }

    def _should_generate_lot(self):
        """Check if lot should be generated for this line"""
        # Check if move exists and is an incoming move
        if not self.move_id:
            return False
        
        # For incoming moves, check picking type instead of location usage
        picking = self.picking_id
        if picking and picking.picking_type_code != 'incoming':
            return False

        # Skip if already has a lot/serial number
        if self.lot_id:
            return False

        # Skip if no quantity done
        if not self.qty_done or self.qty_done <= 0:
            return False

        # Check if product requires lot/serial tracking
        product = self.product_id
        if not product or product.tracking == 'none':
            return False

        return True

    def _auto_generate_lot_serial(self):
        """
        Automatically generate lot/serial numbers for products that require tracking
        but don't have lot/serial numbers assigned yet.
        Only applies to incoming moves (receptions).
        Optimized for performance with large datasets.
        """
        # Group lines by product and tracking type for batch processing
        lines_by_tracking = {}
        for line in self:
            if not line._should_generate_lot():
                continue
            
            product = line.product_id
            tracking = product.tracking
            key = (product.id, tracking)
            
            if key not in lines_by_tracking:
                lines_by_tracking[key] = []
            lines_by_tracking[key].append(line)

        # Process each group
        for (product_id, tracking), lines in lines_by_tracking.items():
            try:
                if tracking == 'serial':
                    self._generate_serial_numbers_batch(lines)
                elif tracking == 'lot':
                    self._generate_lot_numbers_batch(lines)
            except Exception as e:
                _logger.error(
                    "Error auto-generating lot/serial for product %s: %s",
                    product_id, str(e)
                )
                # Continue processing other products
                continue

    def _get_product_prefix(self, product):
        """Get product prefix from first two words of product name"""
        if product.default_code:
            # Use default code if available, take first part
            parts = product.default_code.upper().replace('_', '-').split('-')
            if len(parts) >= 2:
                return f"{parts[0]}-{parts[1]}"
            return parts[0] if parts else "PROD"
        
        # Extract first two words from product name
        name_parts = product.name.upper().split()
        if len(name_parts) >= 2:
            # Take first two words and clean them
            word1 = ''.join(c for c in name_parts[0] if c.isalnum())[:10]
            word2 = ''.join(c for c in name_parts[1] if c.isalnum())[:10]
            return f"{word1}-{word2}"
        elif len(name_parts) == 1:
            # Only one word, use it
            word = ''.join(c for c in name_parts[0] if c.isalnum())[:10]
            return word if word else "PROD"
        else:
            return "PROD"

    def _get_next_lot_sequence(self, product, prefix, company):
        """Get the next lot sequence number for a product"""
        # Get all existing lots for this product
        existing_lots = self.env['stock.lot'].search([
            ('product_id', '=', product.id),
            ('company_id', '=', company.id),
        ], order='id desc', limit=1000)
        
        if not existing_lots:
            return 1
        
        # Find the highest sequence number
        max_seq = 0
        for lot in existing_lots:
            lot_name = lot.name
            # Check if lot name matches our prefix pattern (PREFIX-XXXXX)
            if lot_name.startswith(prefix + '-'):
                try:
                    # Extract number after prefix
                    suffix = lot_name[len(prefix) + 1:]
                    # Try to extract numeric part
                    # Handle formats like: PREFIX-00001, PREFIX-12345, etc.
                    if suffix.isdigit():
                        seq = int(suffix)
                        max_seq = max(max_seq, seq)
                    else:
                        # Try to extract number from end (e.g., PREFIX-ABC-00001)
                        parts = suffix.split('-')
                        if parts and parts[-1].isdigit():
                            seq = int(parts[-1])
                            max_seq = max(max_seq, seq)
                except (ValueError, IndexError):
                    continue
        
        return max_seq + 1

    def _generate_lot_numbers_batch(self, lines):
        """Generate lot numbers for a batch of move lines (optimized)"""
        if not lines:
            return

        product = lines[0].product_id
        company = self.env.company
        
        # Get product prefix (first two words)
        prefix = self._get_product_prefix(product)
        
        # Get next sequence number
        next_seq = self._get_next_lot_sequence(product, prefix, company)

        # Generate lot names for all lines, ensuring uniqueness
        lot_names = []
        current_seq = next_seq
        
        for line in lines:
            # Generate unique lot name
            while True:
                lot_name = f"{prefix}-{current_seq:05d}"
                
                # Check if this lot name already exists
                existing = self.env['stock.lot'].search([
                    ('name', '=', lot_name),
                    ('product_id', '=', product.id),
                    ('company_id', '=', company.id),
                ], limit=1)
                
                if not existing:
                    lot_names.append(lot_name)
                    current_seq += 1
                    break
                else:
                    # If exists, try next number
                    current_seq += 1

        # Batch check which lots already exist (should be none, but double-check)
        existing_lots = self.env['stock.lot'].search([
            ('name', 'in', lot_names),
            ('product_id', '=', product.id),
            ('company_id', '=', company.id),
        ])
        existing_lots_dict = {lot.name: lot.id for lot in existing_lots}

        # Prepare lots to create
        lot_vals_list = []
        lot_assignments = {}
        
        for idx, lot_name in enumerate(lot_names):
            if lot_name in existing_lots_dict:
                lot_assignments[idx] = existing_lots_dict[lot_name]
            else:
                lot_vals_list.append({
                    'name': lot_name,
                    'product_id': product.id,
                    'company_id': company.id,
                })
                lot_assignments[idx] = lot_name

        # Batch create missing lots
        if lot_vals_list:
            created_lots = self.env['stock.lot'].create(lot_vals_list)
            created_lots_dict = {lot.name: lot.id for lot in created_lots}
            
            # Update assignments with created lot IDs
            for idx, value in lot_assignments.items():
                if isinstance(value, str):
                    lot_assignments[idx] = created_lots_dict[value]

        # Assign lots to lines
        for idx, line in enumerate(lines):
            line.lot_id = lot_assignments[idx]

    def _get_next_serial_sequence(self, product, prefix, company):
        """Get the next serial sequence number for a product"""
        # Get all existing serials for this product
        existing_serials = self.env['stock.lot'].search([
            ('product_id', '=', product.id),
            ('company_id', '=', company.id),
        ], order='id desc', limit=1000)
        
        if not existing_serials:
            return 1
        
        # Find the highest sequence number
        max_seq = 0
        for lot in existing_serials:
            lot_name = lot.name
            # Check if lot name matches our prefix pattern (PREFIX-XXXXX)
            if lot_name.startswith(prefix + '-'):
                try:
                    # Extract number after prefix
                    suffix = lot_name[len(prefix) + 1:]
                    # Try to extract numeric part
                    if suffix.isdigit():
                        seq = int(suffix)
                        max_seq = max(max_seq, seq)
                    else:
                        # Try to extract number from end (e.g., PREFIX-ABC-00001)
                        parts = suffix.split('-')
                        if parts and parts[-1].isdigit():
                            seq = int(parts[-1])
                            max_seq = max(max_seq, seq)
                except (ValueError, IndexError):
                    continue
        
        return max_seq + 1

    def _generate_serial_numbers_batch(self, lines):
        """Generate serial numbers for a batch of move lines (optimized)"""
        if not lines:
            return

        product = lines[0].product_id
        company = self.env.company
        
        # Get product prefix (first two words)
        prefix = self._get_product_prefix(product)
        
        # Get next sequence number
        next_seq = self._get_next_serial_sequence(product, prefix, company)
        
        # Process each line (serial numbers need individual handling)
        new_lines_to_create = []
        current_sequence = next_seq - 1  # Will be incremented in loop
        
        for line in lines:
            qty = int(line.qty_done)
            if qty <= 0:
                continue

            # Generate serial names for this line with unique sequence
            serial_names = []
            for i in range(qty):
                # Generate unique serial name
                while True:
                    current_sequence += 1
                    serial_name = f"{prefix}-{current_sequence:05d}"
                    
                    # Check if this serial name already exists
                    existing = self.env['stock.lot'].search([
                        ('name', '=', serial_name),
                        ('product_id', '=', product.id),
                        ('company_id', '=', company.id),
                    ], limit=1)
                    
                    if not existing:
                        serial_names.append(serial_name)
                        break
                    # If exists, continue loop to try next number

            # Batch check which serials already exist (should be none, but double-check)
            existing_lots = self.env['stock.lot'].search([
                ('name', 'in', serial_names),
                ('product_id', '=', product.id),
                ('company_id', '=', company.id),
            ])
            existing_names = set(existing_lots.mapped('name'))
            
            # Prepare lots to create
            lots_to_create = []
            lot_assignments = {}
            
            for serial_name in serial_names:
                if serial_name in existing_names:
                    lot = existing_lots.filtered(lambda l: l.name == serial_name)[:1]
                    lot_assignments[serial_name] = lot.id
                else:
                    lots_to_create.append({
                        'name': serial_name,
                        'product_id': product.id,
                        'company_id': company.id,
                    })
                    lot_assignments[serial_name] = serial_name

            # Batch create missing lots
            if lots_to_create:
                created_lots = self.env['stock.lot'].create(lots_to_create)
                for lot in created_lots:
                    lot_assignments[lot.name] = lot.id

            # Assign first serial to current line
            if serial_names:
                first_serial_name = serial_names[0]
                line.lot_id = lot_assignments[first_serial_name]
                line.qty_done = 1.0
                
                # Create additional lines for remaining serials
                for serial_name in serial_names[1:]:
                    new_lines_to_create.append({
                        'move_id': line.move_id.id,
                        'product_id': product.id,
                        'location_id': line.location_id.id,
                        'location_dest_id': line.location_dest_id.id,
                        'lot_id': lot_assignments[serial_name],
                        'qty_done': 1.0,
                        'product_uom_id': line.product_uom_id.id,
                        'picking_id': line.picking_id.id if line.picking_id else False,
                    })

        # Batch create additional move lines for multiple serials
        if new_lines_to_create:
            self.env['stock.move.line'].create(new_lines_to_create)
