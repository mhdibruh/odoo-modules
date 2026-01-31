# -*- coding: utf-8 -*-
from odoo import models


class ProductPricelist(models.Model):
    _inherit = "product.pricelist"

    def _compute_price_rule(self, products, quantity, currency=None, uom=None, date=False, compute_price=True, **kwargs):
        """Filter margin_band AND brand items before selecting the rule.

        - Keep the original behavior: skip margin_band items whose margin% is
          outside [min; max].
        - Add brand behavior: if a pricelist item has sh_brand_id set, it only
          applies to products of that brand.
        """
        self.ensure_one()
        date = date or self._context.get("date")  # keep compatibility with standard behavior

        # Let Odoo decide which items are applicable (product/category/date/qty rules)
        # Then we apply an extra filter ONLY for our custom compute_price=margin_band.
        rules_by_product = self._get_applicable_rules(products, date, **kwargs)

        res = {}
        for product in products:
            if isinstance(rules_by_product, dict):
                rules = rules_by_product.get(product, self.env["product.pricelist.item"])
            else:
                rules = rules_by_product  # recordset -> pas de .get()

            chosen_price = 0.0
            chosen_rule = False

            for rule in rules:
                # Extra BRAND filtering:
                # If a rule has a brand set (sh_brand_id), only keep it when
                # the product's brand matches that brand.
                if getattr(rule, "sh_brand_id", False):
                    # Brand is usually on product.template in sh_product_brand,
                    # sometimes also on product.product. We check both.
                    product_brand = (
                        getattr(product, "sh_brand_id", False)
                        or getattr(getattr(product, "product_tmpl_id", False), "sh_brand_id", False)
                    )
                    if not product_brand or product_brand.id != rule.sh_brand_id.id:
                        # Brand does not match: skip this rule and try the next one.
                        continue

                # Extra margin band filtering
                if rule.compute_price == "margin_band":
                    pv = rule._get_pv_base_price(product, uom=uom)
                    margin_pct = rule._compute_margin_pct_from_pv(product, pv, currency=currency)
                    if not rule._is_margin_in_band(margin_pct):
                        continue

                # Compute price for this rule using standard engine (which will call our overridden _compute_price)
                price = rule._compute_price(product, quantity, uom, date, currency)

                # Standard engine returns first match in sequence order
                chosen_price = price
                chosen_rule = rule.id
                break

            res[product.id] = (chosen_price, chosen_rule)

        return res
