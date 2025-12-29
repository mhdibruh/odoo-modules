# -*- coding: utf-8 -*-
from odoo import fields, models


class ProductPricelistItem(models.Model):
    _inherit = "product.pricelist.item"

    margin_percentage_from = fields.Float(
        string="Margin % From",
        digits='Product Price',
    )
    margin_percentage_to = fields.Float(
        string="Margin % To",
        digits='Product Price',
    )

    def _is_applicable_for(self, product, qty_in_product_uom):
        # 1️⃣ Standard Odoo checks first (VERY important)
        if not super()._is_applicable_for(product, qty_in_product_uom):
            return False

        # 2️⃣ No margin condition → fast exit (HOT PATH)
        if not (self.margin_percentage_from or self.margin_percentage_to):
            return True

        # 3️⃣ Get PV (list price) - inline for performance
        pv = product.list_price or 0.0
        if not pv:
            return False

        # 4️⃣ Compute margin percentage INLINE (fast, no function call)
        cost = product.standard_price or 0.0
        if not cost:
            return False

        margin_pct = (pv - cost) / cost * 100.0

        # 5️⃣ Range check (branch-minimized)
        if self.margin_percentage_from and margin_pct < self.margin_percentage_from:
            return False
        if self.margin_percentage_to and margin_pct > self.margin_percentage_to:
            return False

        return True
