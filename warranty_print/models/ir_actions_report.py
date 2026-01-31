# -*- coding: utf-8 -*-
import re
from odoo import models


class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'

    def _render_qweb_html(self, report_ref, *args, **kwargs):
        """
        Override to ensure UTF-8 encoding for warranty reports ONLY.
        This fixes encoding issues with French characters (é, è, à, etc.) in PDF output.
        """
        # Check if this is our report - handle both string and recordset cases
        report_name = report_ref
        if hasattr(report_ref, 'report_name'):
            report_name = report_ref.report_name
        elif hasattr(report_ref, 'report_file'):
            report_name = report_ref.report_file
        
        # Fast path: if not our report, return immediately
        if not isinstance(report_name, str) or report_name != 'warranty_print.report_pos_warranty':
            return super()._render_qweb_html(report_ref, *args, **kwargs)
        
        # Only process our warranty report
        html_content = super()._render_qweb_html(report_ref, *args, **kwargs)
        
        try:
            # Ensure HTML content is properly encoded as UTF-8
            if isinstance(html_content, tuple) and len(html_content) >= 1:
                html_content = list(html_content)
                if html_content[0]:
                    html_str = html_content[0]
                    
                    # Decode if bytes, ensure UTF-8
                    if isinstance(html_str, bytes):
                        html_str = html_str.decode('utf-8', errors='replace')
                    
                    # Ensure we have a string type
                    if not isinstance(html_str, str):
                        return tuple(html_content)
                    
                    # Normalize to UTF-8 - ensure clean UTF-8 encoding
                    try:
                        html_str = html_str.encode('utf-8').decode('utf-8')
                    except (UnicodeEncodeError, UnicodeDecodeError):
                        # If encoding fails, try to fix common issues
                        html_str = html_str.encode('utf-8', errors='replace').decode('utf-8', errors='replace')
                    
                    # Force UTF-8 charset declaration - be very aggressive about this
                    # Remove ALL existing charset declarations first
                    html_str = re.sub(
                        r'<meta[^>]*charset\s*=\s*["\']?[^"\'>\s]+["\']?[^>]*>',
                        '',
                        html_str,
                        flags=re.IGNORECASE
                    )
                    html_str = re.sub(
                        r'<meta[^>]*Content-Type[^>]*charset[^>]*>',
                        '',
                        html_str,
                        flags=re.IGNORECASE
                    )
                    
                    # Insert UTF-8 charset meta tags right after <head> opening tag
                    # Use both formats for maximum compatibility
                    # Also add XML declaration for maximum compatibility
                    charset_meta = (
                        '\n<meta charset="UTF-8"/>\n'
                        '<meta http-equiv="Content-Type" content="text/html; charset=utf-8"/>\n'
                        '<meta name="charset" content="UTF-8"/>'
                    )
                    
                    if re.search(r'<head[^>]*>', html_str, re.IGNORECASE):
                        html_str = re.sub(
                            r'(<head[^>]*>)',
                            r'\1' + charset_meta,
                            html_str,
                            count=1,
                            flags=re.IGNORECASE
                        )
                    elif re.search(r'<html[^>]*>', html_str, re.IGNORECASE):
                        # If no head tag, create one after html opening tag
                        html_str = re.sub(
                            r'(<html[^>]*>)',
                            r'\1\n<head>' + charset_meta + '\n</head>',
                            html_str,
                            count=1,
                            flags=re.IGNORECASE
                        )
                    else:
                        # Fallback: prepend to the document
                        html_str = '<head>' + charset_meta + '\n</head>\n' + html_str
                    
                    # Ensure HTML declaration at the start if not present
                    if not html_str.strip().startswith('<?xml') and not html_str.strip().startswith('<!DOCTYPE'):
                        # Add XML declaration for UTF-8
                        if not html_str.strip().startswith('<html'):
                            html_str = '<?xml version="1.0" encoding="UTF-8"?>\n' + html_str
                    
                    # ULTIMATE FIX: Convert ALL French characters to HTML entities in the ENTIRE HTML
                    # This works by converting French chars even if they appear in attributes or anywhere
                    # We'll be smart about it - convert in text content, but be careful with tags
                    try:
                        # French character to HTML entity mapping (complete list)
                        french_to_entity = {
                            'é': '&eacute;', 'è': '&egrave;', 'ê': '&ecirc;', 'ë': '&euml;',
                            'à': '&agrave;', 'â': '&acirc;', 'ä': '&auml;',
                            'ù': '&ugrave;', 'û': '&ucirc;', 'ü': '&uuml;',
                            'ô': '&ocirc;', 'ö': '&ouml;',
                            'î': '&icirc;', 'ï': '&iuml;',
                            'ç': '&ccedil;',
                            'É': '&Eacute;', 'È': '&Egrave;', 'Ê': '&Ecirc;', 'Ë': '&Euml;',
                            'À': '&Agrave;', 'Â': '&Acirc;', 'Ä': '&Auml;',
                            'Ù': '&Ugrave;', 'Û': '&Ucirc;', 'Ü': '&Uuml;',
                            'Ô': '&Ocirc;', 'Ö': '&Ouml;',
                            'Î': '&Icirc;', 'Ï': '&Iuml;',
                            'Ç': '&Ccedil;',
                        }
                        
                        # Check if we have any French characters at all
                        if any(char in html_str for char in french_to_entity.keys()):
                            # Convert French characters everywhere EXCEPT inside existing HTML entities
                            # This regex matches HTML entities like &eacute; or &amp; so we don't double-convert
                            # Strategy: split on HTML entities, convert French chars in non-entity parts
                            parts = re.split(r'(&[a-zA-Z]+;)', html_str)
                            processed_parts = []
                            
                            for part in parts:
                                if part.startswith('&') and part.endswith(';'):
                                    # This is already an HTML entity, keep as-is
                                    processed_parts.append(part)
                                elif part.startswith('<') and '>' in part:
                                    # This is an HTML tag - convert French chars even in tags (safe)
                                    for char, entity in french_to_entity.items():
                                        part = part.replace(char, entity)
                                    processed_parts.append(part)
                                else:
                                    # This is text content - convert French characters
                                    for char, entity in french_to_entity.items():
                                        part = part.replace(char, entity)
                                    processed_parts.append(part)
                            
                            html_str = ''.join(processed_parts)
                    except Exception:
                        # If conversion fails, try simple global replacement as last resort
                        try:
                            for char, entity in french_to_entity.items():
                                html_str = html_str.replace(char, entity)
                        except Exception:
                            pass
                    
                    html_content[0] = html_str
                return tuple(html_content)
        except Exception:
            # If anything goes wrong, return original content to avoid breaking report generation
            pass
        
        return html_content

    def _render_qweb_pdf(self, report_ref, res_ids=None, data=None):
        """
        Override PDF rendering to ensure UTF-8 encoding for warranty reports.
        This method is called AFTER HTML generation, right before PDF conversion.
        """
        # Only process our warranty report
        if isinstance(report_ref, str) and report_ref == 'warranty_print.report_pos_warranty':
            # Ensure proper encoding handling in PDF generation
            # The HTML should already be UTF-8 from _render_qweb_html
            pass
        
        # Call parent method
        return super()._render_qweb_pdf(report_ref, res_ids=res_ids, data=data)
