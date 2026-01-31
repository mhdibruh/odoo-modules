from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class LabelConfig(models.Model):
    _name = "barcode.label.config"
    _description = "ZPL Label Configuration (50x25 Custom)"
    _rec_name = "display_name"
    _order = "company_id, id desc"

    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    active = fields.Boolean(default=True)

    width_mm = fields.Integer(string="Width (mm)", default=50, required=True)
    height_mm = fields.Integer(string="Height (mm)", default=25, required=True)

    copies_per_label = fields.Integer(default=1, required=True)

    zebra_host = fields.Char(string="Zebra printer IP/Host", default="")
    zebra_port = fields.Integer(string="Port", default=9100, required=True)
    zebra_dpi = fields.Selection(
        [("203", "203 dpi"), ("300", "300 dpi")],
        default="203",
        required=True,
    )

    display_name = fields.Char(compute="_compute_display_name", store=False)

    @api.depends("company_id", "width_mm", "height_mm")
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = _("%(company)s - %(w)sx%(h)s mm") % {
                "company": rec.company_id.display_name,
                "w": rec.width_mm,
                "h": rec.height_mm,
            }

    @api.constrains("width_mm", "height_mm", "copies_per_label", "zebra_port")
    def _check_values(self):
        for rec in self:
            if rec.width_mm <= 0 or rec.height_mm <= 0:
                raise ValidationError(_("Width/Height must be positive."))
            if rec.width_mm > 200 or rec.height_mm > 200:
                raise ValidationError(_("Width/Height seems too large for a label (max 200mm)."))
            if rec.copies_per_label < 1 or rec.copies_per_label > 20:
                raise ValidationError(_("Copies per label must be between 1 and 20."))
            if rec.zebra_port < 1 or rec.zebra_port > 65535:
                raise ValidationError(_("Invalid TCP port."))

    def _ensure_admin_write(self):
        if not self.env.user.has_group("barcode_printing_format.group_label_config_admin"):
            raise AccessError(_("Only administrators can modify label configuration."))

    def write(self, vals):
        self._ensure_admin_write()
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group("barcode_printing_format.group_label_config_admin"):
            raise AccessError(_("Only administrators can create label configuration."))
        return super().create(vals_list)

    def unlink(self):
        self._ensure_admin_write()
        return super().unlink()

    @api.model
    def get_company_config(self, company=None):
        company = company or self.env.company
        rec = self.search([("company_id", "=", company.id), ("active", "=", True)], limit=1)
        if rec:
            return rec
        # Create a default config once (admin-only). If non-admin reads and none exists, return a virtual default.
        if self.env.user.has_group("barcode_printing_format.group_label_config_admin"):
            return self.create({"company_id": company.id})
        return self.new({"company_id": company.id})

