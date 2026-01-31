# -*- coding: utf-8 -*-
# Part of Softhealer Technologies.

from odoo import models, fields, api, _
from odoo.exceptions import UserError
import re


class ShZPLLabelGenerator(models.Model):
    """ZPL Label Generator for 5x2.5cm labels with optimized barcode sizing"""
    _name = 'sh.zpl.label.generator'
    _description = 'ZPL Label Generator'

    name = fields.Char('Name', required=True, default='ZPL Label Configuration')
    width_mm = fields.Integer('Width (mm)', default=50, required=True, help='Label width in millimeters (1-200)')
    height_mm = fields.Integer('Height (mm)', default=25, required=True, help='Label height in millimeters (1-200)')
    dpi = fields.Selection([('203', '203 DPI'), ('300', '300 DPI')], default='203', required=True, string='Printer DPI')
    copies_per_label = fields.Integer('Copies Per Label', default=1, help='Number of copies to print per label (1-20)')
    printer_ip = fields.Char('Zebra Printer IP/Host', default='127.0.0.1', help='IP address or hostname of Zebra printer')
    printer_port = fields.Integer('Printer Port', default=9100, help='TCP port for printer communication')
    batch_size = fields.Integer('Batch Size', default=100, help='Number of labels to process per batch for performance')

    @api.constrains('width_mm', 'height_mm', 'copies_per_label')
    def _check_dimensions(self):
        """Validate label dimensions and copies"""
        for rec in self:
            if not (1 <= rec.width_mm <= 200):
                raise UserError(_('Width must be between 1 and 200 mm'))
            if not (1 <= rec.height_mm <= 200):
                raise UserError(_('Height must be between 1 and 200 mm'))
            if not (1 <= rec.copies_per_label <= 20):
                raise UserError(_('Copies per label must be between 1 and 20'))

    def _mm_to_dots(self, mm):
        """Convert millimeters to dots based on DPI"""
        dpi = int(self.dpi)
        return int((mm * dpi) / 25.4)

    @staticmethod
    def _zpl_escape(text):
        """Escape special characters for ZPL output"""
        if not text:
            return ''
        # Replace special characters that might cause issues in ZPL
        text = str(text)
        # Escape special ZPL characters
        text = text.replace('^', '\\^')
        text = text.replace('~', '\\~')
        # Truncate to reasonable length for label
        return text[:100]

    @staticmethod
    def _is_valid_ean13(barcode):
        """Check if barcode is a valid EAN-13 (exactly 13 digits)"""
        if not barcode:
            return False
        # Remove any whitespace
        barcode = str(barcode).strip()
        # Check if exactly 13 digits
        return bool(re.match(r'^\d{13}$', barcode))

    @staticmethod
    def _estimate_code128_width(data, module_width):
        """
        Estimate Code128 barcode width in dots
        Formula: (11 × character_count + 35) × module_width
        """
        if not data:
            return 0
        char_count = len(str(data))
        return (11 * char_count + 35) * module_width

    @staticmethod
    def _estimate_ean13_width(module_width):
        """
        Estimate EAN-13 barcode width in dots
        EAN-13 has fixed width: ~115 modules including quiet zones
        """
        return 115 * module_width

    def _calculate_barcode_params(self, barcode_data, barcode_type, usable_width):
        """
        Calculate optimal barcode module width to fit within label
        Returns: (module_width, x_offset)
        """
        # Start with default module width of 2
        module_width = 2
        x_offset = 0

        if barcode_type == 'EAN13':
            estimated_width = self._estimate_ean13_width(module_width)
        else:  # Code128
            estimated_width = self._estimate_code128_width(barcode_data, module_width)

        # If barcode would overflow, reduce module width to 1
        if estimated_width > usable_width:
            module_width = 1
            if barcode_type == 'EAN13':
                estimated_width = self._estimate_ean13_width(module_width)
            else:
                estimated_width = self._estimate_code128_width(barcode_data, module_width)

        return module_width, x_offset

    def _generate_zpl_label(self, product, lot_serial=None):
        """
        Generate ZPL code for a single label following the 5x2.5cm specification
        
        Layout:
        - Product Name (Top, 8% from top)
        - EAN Label "EAN:" (19% from top)
        - EAN Barcode (27% from top, 14% height)
        - SN Label "SN:" (50% from top)
        - SN Barcode (58% from top, 22% height)
        """
        # Calculate dimensions in dots
        label_width = self._mm_to_dots(self.width_mm)
        label_height = self._mm_to_dots(self.height_mm)
        
        # Calculate margins (5% left/right)
        margin_x = int(label_width * 0.05)
        usable_width = int(label_width * 0.90)
        
        # Calculate vertical positions (as percentages of label height)
        pos_product_name = int(label_height * 0.08)
        pos_ean_label = int(label_height * 0.19)
        pos_ean_barcode = int(label_height * 0.27)
        pos_sn_label = int(label_height * 0.50)
        pos_sn_barcode = int(label_height * 0.58)
        
        # Calculate barcode heights
        ean_barcode_height = int(label_height * 0.14)
        sn_barcode_height = int(label_height * 0.22)
        
        # Start ZPL label
        zpl = [
            '^XA',  # Start of label format
            '^CI28',  # UTF-8 encoding
            f'^PW{label_width}',  # Print width in dots
            f'^LL{label_height}',  # Label length in dots
            '^LH0,0',  # Label home position (top-left)
        ]
        
        # 1. Product Name (Top Section)
        product_name = self._zpl_escape(product.display_name or '')
        if len(product_name) > 50:
            product_name = product_name[:50]
        
        zpl.append(f'^FO{margin_x},{pos_product_name}^A0N,18,18^FB{usable_width},1,0,L^FD{product_name}^FS')
        
        # 2. EAN Label Text
        zpl.append(f'^FO{margin_x},{pos_ean_label}^A0N,14,14^FDEAN:^FS')
        
        # 3. EAN Barcode (only if product has barcode)
        if product.barcode:
            barcode_value = str(product.barcode).strip()
            
            # Determine if EAN-13 or Code128
            if self._is_valid_ean13(barcode_value):
                # Use EAN-13
                module_width, _ = self._calculate_barcode_params(barcode_value, 'EAN13', usable_width)
                # Center the barcode
                ean_estimated_width = self._estimate_ean13_width(module_width)
                ean_x_pos = margin_x + (usable_width - ean_estimated_width) // 2
                
                zpl.append(f'^FO{ean_x_pos},{pos_ean_barcode}^BY{module_width},2,{ean_barcode_height}^BEN,{ean_barcode_height},Y,N^FD{barcode_value}^FS')
            else:
                # Fallback to Code128
                module_width, _ = self._calculate_barcode_params(barcode_value, 'Code128', usable_width)
                # Center the barcode
                code128_estimated_width = self._estimate_code128_width(barcode_value, module_width)
                code128_x_pos = margin_x + (usable_width - code128_estimated_width) // 2
                
                zpl.append(f'^FO{code128_x_pos},{pos_ean_barcode}^BY{module_width},2,{ean_barcode_height}^BCN,{ean_barcode_height},Y,N,N^FD{barcode_value}^FS')
        
        # 4. SN Label Text
        zpl.append(f'^FO{margin_x},{pos_sn_label}^A0N,14,14^FDSN:^FS')
        
        # 5. SN Barcode (only if lot/serial exists)
        if lot_serial:
            sn_value = self._zpl_escape(str(lot_serial))
            sn_length = len(sn_value)
            
            # Dynamic sizing for long serial numbers
            if sn_length >= 10:
                # Use narrower module width and shift left for long serials
                sn_module_width = 1
                sn_x_offset = -10
            else:
                sn_module_width = 2
                sn_x_offset = 0
            
            # Calculate module width to fit
            module_width, _ = self._calculate_barcode_params(sn_value, 'Code128', usable_width)
            if sn_length >= 10:
                module_width = 1  # Force narrow width for long serials
            
            # Center the barcode with offset
            sn_estimated_width = self._estimate_code128_width(sn_value, module_width)
            sn_x_pos = margin_x + (usable_width - sn_estimated_width) // 2 + sn_x_offset
            if sn_x_pos < margin_x:
                sn_x_pos = margin_x  # Prevent negative position
            
            zpl.append(f'^FO{sn_x_pos},{pos_sn_barcode}^BY{module_width},{module_width},{sn_barcode_height}^BCN,{sn_barcode_height},Y,N,N^FD{sn_value}^FS')
        
        # End of label
        zpl.append('^XZ')
        
        return '\n'.join(zpl)

    def generate_labels_for_products(self, product_ids):
        """
        Generate ZPL labels for multiple products
        Returns: ZPL string ready to send to printer
        """
        if not product_ids:
            raise UserError(_('No products selected for label generation'))
        
        products = self.env['product.product'].sudo().browse(product_ids)
        zpl_output = []
        
        for product in products:
            if not product.exists():
                continue
            
            # Generate label (without lot/serial for product-level printing)
            for _ in range(self.copies_per_label):
                zpl_output.append(self._generate_zpl_label(product, lot_serial=None))
        
        return '\n'.join(zpl_output)

    def generate_labels_for_picking(self, picking_id):
        """
        Generate ZPL labels for stock picking with lot/serial numbers
        One label per qty_done unit
        """
        picking = self.env['stock.picking'].sudo().browse(picking_id)
        if not picking.exists():
            raise UserError(_('Invalid stock picking'))
        
        zpl_output = []
        
        # Process move lines with lot/serial tracking
        move_lines = self.env['stock.move.line'].sudo().search([
            ('picking_id', '=', picking_id),
            ('product_id', '!=', False),
            ('qty_done', '>', 0)
        ])
        
        for move_line in move_lines:
            product = move_line.product_id
            qty_done = int(move_line.qty_done)
            
            # Get lot/serial number
            lot_serial = None
            if move_line.lot_id:
                lot_serial = move_line.lot_id.name
            elif move_line.lot_name:
                lot_serial = move_line.lot_name
            
            # Generate one label per unit of qty_done
            for _ in range(qty_done):
                for _ in range(self.copies_per_label):
                    zpl_output.append(self._generate_zpl_label(product, lot_serial=lot_serial))
        
        return '\n'.join(zpl_output)

    def generate_labels_batch(self, data_list):
        """
        Generate labels in batches for performance optimization
        data_list: [{'product_id': int, 'qty': int, 'lot_serial': str}, ...]
        """
        zpl_output = []
        batch_count = 0
        
        for data in data_list:
            product = self.env['product.product'].sudo().browse(data.get('product_id'))
            if not product.exists():
                continue
            
            qty = data.get('qty', 1)
            lot_serial = data.get('lot_serial', None)
            
            for _ in range(qty):
                for _ in range(self.copies_per_label):
                    zpl_output.append(self._generate_zpl_label(product, lot_serial=lot_serial))
                    batch_count += 1
                    
                    # Commit after each batch for memory management
                    if batch_count >= self.batch_size:
                        batch_count = 0
                        self.env.cr.commit()
        
        return '\n'.join(zpl_output)

    def action_print_test_label(self):
        """Test action to generate sample ZPL label"""
        # Get first available product
        product = self.env['product.product'].sudo().search([('barcode', '!=', False)], limit=1)
        if not product:
            raise UserError(_('No product with barcode found for test label'))
        
        zpl = self._generate_zpl_label(product, lot_serial='TEST12345')
        
        # Return as downloadable text file
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/?model={self._name}&id={self.id}&field=zpl_output&filename=test_label.zpl',
            'target': 'new',
        }

    zpl_output = fields.Text('ZPL Output', compute='_compute_zpl_test_output', store=False)

    @api.depends('width_mm', 'height_mm', 'dpi')
    def _compute_zpl_test_output(self):
        """Generate test ZPL for preview"""
        for rec in self:
            if not rec.id:
                rec.zpl_output = '# Save the record to generate preview'
                continue
            product = self.env['product.product'].sudo().search([('barcode', '!=', False)], limit=1)
            if product:
                rec.zpl_output = rec._generate_zpl_label(product, lot_serial='SAMPLE123')
            else:
                rec.zpl_output = '# No products with barcode available for test'
