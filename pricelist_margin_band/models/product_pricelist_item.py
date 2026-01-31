# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ProductPricelistItem(models.Model):
    _inherit = "product.pricelist.item"

    compute_price = fields.Selection(
        selection_add=[('margin_band', 'Margin% band (custom)')],
        ondelete={'margin_band': 'set default'},  # ✅ obligatoire en Odoo 16
    )

    margin_min_pct = fields.Float(string="Margin min (%)", default=0.0, help="Lower bound (inclusive). Leave 0 for no minimum.")
    margin_max_pct = fields.Float(string="Margin max (%)", default=0.0, help="Upper bound (inclusive). Leave 0 for no maximum.")

    margin_price_base = fields.Selection([
        ("list_price", "Sales Price (list price)"),
    ], default="list_price", required=True, string="PV base")

    margin_formula = fields.Selection([
        ("discount", "PV - discount %"),
        ("divide", "PV / coefficient"),
        ("multiply", "PV * coefficient"),
        ("margin_factor", "Cost + (PV - Cost) * factor"),
    ], default="discount", string="Formula", help="How to compute the final price when the margin% band matches.")

    margin_value = fields.Float(string="Value", default=0.0,
                        help="Discount %% (e.g. 8), or coefficient (e.g. 1.08), or factor (e.g. 0.5).")

    @api.constrains("compute_price", "margin_min_pct", "margin_max_pct", "margin_value", "margin_formula")
    def _check_margin_band_settings(self):
        for r in self:
            if r.compute_price != "margin_band":
                continue
            if r.margin_min_pct < 0 or r.margin_max_pct < 0:
                raise ValidationError("Margin min/max (%) must be >= 0.")
            if r.margin_max_pct and r.margin_min_pct and r.margin_min_pct > r.margin_max_pct:
                raise ValidationError("Margin min (%) cannot be greater than margin max (%).")

            if r.margin_formula == "discount":
                if r.margin_value < 0 or r.margin_value > 100:
                    raise ValidationError("Discount % must be between 0 and 100.")
            elif r.margin_formula in ("divide", "multiply"):
                if r.margin_value <= 0:
                    raise ValidationError("Coefficient must be > 0.")
            elif r.margin_formula == "margin_factor":
                if r.margin_value < 0:
                    raise ValidationError("Factor must be >= 0.")

    def _get_pv_base_price(self, product, uom=None):
        # PV: product list price (sales price). Respect UoM if provided.
        price = product.lst_price  # already in product's UoM
        if uom and product.uom_id and uom != product.uom_id:
            price = product.uom_id._compute_price(price, uom)
        return price

    def _compute_margin_pct_from_pv(self, product, pv_price, currency=None):
        cost = product.standard_price or 0.0
        if not pv_price:
            return 0.0
        return (pv_price - cost) / pv_price * 100.0

    def _is_margin_in_band(self, margin_pct):
        self.ensure_one()
        if self.margin_min_pct and margin_pct < self.margin_min_pct:
            return False
        if self.margin_max_pct and margin_pct > self.margin_max_pct:
            return False
        return True

    def _compute_price(self, product, quantity, uom, date, currency=None):
        """Override to support compute_price='margin_band'."""
        self.ensure_one()
        if self.compute_price != "margin_band":
            return super()._compute_price(product, quantity, uom, date, currency=currency)

        pv = self._get_pv_base_price(product, uom=uom)
        cost = product.standard_price or 0.0

        # If PV is 0, fallback to standard behavior: 0
        if not pv:
            return 0.0

        if self.margin_formula == "discount":
            price = pv * (1.0 - (self.margin_value or 0.0) / 100.0)
        elif self.margin_formula == "divide":
            price = pv / (self.margin_value or 1.0)
        elif self.margin_formula == "multiply":
            price = pv * (self.margin_value or 1.0)
        elif self.margin_formula == "margin_factor":
            margin_amt = pv - cost
            price = cost + (margin_amt * (self.margin_value or 0.0))
        else:
            price = pv

        # Currency conversion is handled by pricelist engine; keep as is.
        return price
