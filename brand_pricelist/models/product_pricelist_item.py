# -*- coding: utf-8 -*-
from odoo import fields, models


class ProductPricelistItem(models.Model):
    _inherit = "product.pricelist.item"

    sh_brand_id = fields.Many2one(
        "sh.product.brand",
        string="Brand",
        help="Apply this price rule only to products of this brand.",
    )

    applied_on = fields.Selection(
        selection_add=[("brand", "Product Brand")],
        ondelete={"brand": "set default"},
    )

    def _is_applicable_for(self, product, qty_in_product_uom):
        """
        Extend Odoo pricelist logic to support brand-based rules.

        This method is executed by Odoo core for:
        - Backend sales
        - POS pricing
        - Repricing on customer/pricelist change

        It MUST remain deterministic and lightweight.
        """

        # 1️⃣ Always respect core Odoo applicability logic
        if not super()._is_applicable_for(product, qty_in_product_uom):
            return False

        # 2️⃣ Only handle our custom brand rule here
        if self.applied_on != "brand":
            return True

        # 3️⃣ Brand rule must explicitly define a brand
        if not self.sh_brand_id:
            return False

        # 4️⃣ Resolve product brand (variant or template)
        product_brand = (
            getattr(product, "sh_brand_id", False)
            or getattr(
                getattr(product, "product_tmpl_id", False),
                "sh_brand_id",
                False,
            )
        )

        # 5️⃣ Apply rule strictly to matching brand
        return bool(product_brand) and product_brand.id == self.sh_brand_id.id
