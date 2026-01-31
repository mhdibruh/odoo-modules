from odoo import models, fields
class ColorPalette(models.Model):
    _name = "color.palette"
    _description = "Color Palette"
    _rec_name = "label"

    label = fields.Char(string="Color Name", required=True, help="Human friendly color name, e.g. Sky Blue.")
    name = fields.Char(string="Color Value", required=True, help="Actual CSS color value, e.g. #3498db or red.")
    
    def action_open_add_color(self):
        """Open the Add Color wizard"""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Add Color',
            'res_model': 'color.palette',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_label': 'New Color', 'default_name': '#000000'},
        }
