# -*- coding: utf-8 -*-
# Part of Softhealer Technologies.

from odoo import api, models, _
from odoo.exceptions import UserError
import re


class ZPLBarcodeReport(models.AbstractModel):
    """ZPL Report Generator for 5x2.5cm labels following exact specifications"""
    _name = 'report.sh_all_in_one_barcode_label.zpl_barcode_report_doc'
    _description = 'ZPL Barcode Report'

    @staticmethod
    def _zpl_escape(text):
        """Escape special characters for ZPL output"""
        if not text:
            return ''
        text = str(text)
        # Escape special ZPL characters
        text = text.replace('^', '\\^')
        text = text.replace('~', '\\~')
        return text[:100]

    @staticmethod
    def _is_valid_ean13(barcode):
        """Check if barcode is a valid EAN-13 (exactly 13 digits)"""
        if not barcode:
            return False
        barcode = str(barcode).strip()
        return bool(re.match(r'^\d{13}$', barcode))

    @staticmethod
    def _estimate_code128_width(data, module_width):
        """Estimate Code128 barcode width in dots"""
        if not data:
            return 0
        char_count = len(str(data))
        return (11 * char_count + 35) * module_width

    @staticmethod
    def _estimate_ean13_width(module_width):
        """Estimate EAN-13 barcode width in dots (~115 modules)"""
        return 115 * module_width

    def _mm_to_dots(self, mm, dpi):
        """Convert millimeters to dots based on DPI"""
        return int((mm * int(dpi)) / 25.4)

    def _calculate_barcode_params(self, barcode_data, barcode_type, usable_width):
        """Calculate optimal barcode module width to fit within label"""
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

    def _generate_zpl_label(self, product, lot_serial=None, width_mm=50, height_mm=25, dpi='203'):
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
        label_width = self._mm_to_dots(width_mm, dpi)
        label_height = self._mm_to_dots(height_mm, dpi)
        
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
        
        # 1. Product Name (Top Section) - 18x18 font, left-aligned, wrapped
        product_name = self._zpl_escape(product.display_name or '')
        if len(product_name) > 50:
            product_name = product_name[:50]
        
        zpl.append(f'^FO{margin_x},{pos_product_name}^A0N,18,18^FB{usable_width},1,0,L^FD{product_name}^FS')
        
        # 2. EAN Label Text - 14x14 font
        zpl.append(f'^FO{margin_x},{pos_ean_label}^A0N,14,14^FDEAN:^FS')
        
        # 3. EAN Barcode (only if product has barcode)
        if product.barcode:
            barcode_value = str(product.barcode).strip()
            
            # Determine if EAN-13 or Code128
            if self._is_valid_ean13(barcode_value):
                # Use EAN-13
                module_width, _ = self._calculate_barcode_params(barcode_value, 'EAN13', usable_width)
                ean_estimated_width = self._estimate_ean13_width(module_width)
                ean_x_pos = margin_x + (usable_width - ean_estimated_width) // 2
                
                zpl.append(f'^FO{ean_x_pos},{pos_ean_barcode}^BY{module_width},2,{ean_barcode_height}^BEN,{ean_barcode_height},Y,N^FD{barcode_value}^FS')
            else:
                # Fallback to Code128
                module_width, _ = self._calculate_barcode_params(barcode_value, 'Code128', usable_width)
                code128_estimated_width = self._estimate_code128_width(barcode_value, module_width)
                code128_x_pos = margin_x + (usable_width - code128_estimated_width) // 2
                
                zpl.append(f'^FO{code128_x_pos},{pos_ean_barcode}^BY{module_width},2,{ean_barcode_height}^BCN,{ean_barcode_height},Y,N,N^FD{barcode_value}^FS')
        
        # 4. SN Label Text - 14x14 font
        zpl.append(f'^FO{margin_x},{pos_sn_label}^A0N,14,14^FDSN:^FS')
        
        # 5. SN Barcode (only if lot/serial exists)
        if lot_serial:
            sn_value = self._zpl_escape(str(lot_serial))
            sn_length = len(sn_value)
            
            # Dynamic sizing for long serial numbers
            if sn_length >= 10:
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

    @api.model
    def _get_report_values(self, docids, data=None):
        """Generate ZPL code for labels"""
        data = dict(data or {})
        template_id = self.env['sh.dynamic.template'].sudo().browse(
            data.get('sh_lable_template_id'))
        
        # Get label dimensions from template or use defaults
        width_mm = template_id.sh_page_width if template_id else 50
        height_mm = template_id.sh_page_height if template_id else 25
        dpi = '203'  # Default DPI
        
        zpl_output = []
        
        # Process products
        for record in data.get('product_dic', []):
            product = self.env['product.product'].sudo().browse(int(record.get('product_id')))
            if not product.exists():
                continue
            
            # Get lot/serial number
            lot_serial = None
            if record.get('sh_lot_print') and record.get('sh_lot_number'):
                lot_serial = record.get('sh_lot_number')
            
            # Generate labels based on quantity
            qty = record.get('qty', 1)
            for _ in range(qty):
                zpl_label = self._generate_zpl_label(
                    product, 
                    lot_serial=lot_serial,
                    width_mm=width_mm,
                    height_mm=height_mm,
                    dpi=dpi
                )
                zpl_output.append(zpl_label)
        
        data.update({
            'zpl_output': '\n'.join(zpl_output),
            'width_mm': width_mm,
            'height_mm': height_mm,
            'dpi': dpi,
        })
        return data
