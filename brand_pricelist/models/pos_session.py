# -*- coding: utf-8 -*-
from odoo import models


class PosSession(models.Model):
    _inherit = "pos.session"

    def _loader_params_product_product(self):
        """
        Ensure POS loads the product brand field.
        Required so server-side brand rules can be evaluated correctly.
        """
        params = super()._loader_params_product_product()
        search_params = params.setdefault("search_params", {})
        fields = search_params.setdefault("fields", [])

        if "sh_brand_id" not in fields:
            fields.append("sh_brand_id")

        return params

    def _product_pricelist_item_fields(self):
        """
        Load required pricelist item fields for server-side evaluation.

        No client-side filtering is performed — POS relies on Odoo core
        pricing logic which calls `_is_applicable_for`.
        """
        fields = super()._product_pricelist_item_fields()

        for field_name in ("applied_on", "sh_brand_id"):
            if field_name not in fields:
                fields.append(field_name)

        return fields
