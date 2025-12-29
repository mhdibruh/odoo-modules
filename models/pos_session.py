# -*- coding: utf-8 -*-
"""
POS Session  Margin-Based Pricelist Item Loader
================================================

This module enriches POS pricelist items with margin constraints:
    - margin_percentage_from
    - margin_percentage_to
"""

import logging
import time
from odoo import models

_logger = logging.getLogger(__name__)

# Hard safety limits
_MAX_PRICELIST_ITEMS = 50000
_SLOW_LOG_THRESHOLD_MS = 300


class PosSession(models.Model):
    _inherit = "pos.session"

    # -------------------------------------------------------------------------
    # POS PRODUCT LOADER EXTENSION
    # -------------------------------------------------------------------------
    def _loader_params_product_product(self):
        """
        Ensure `standard_price` is available in POS.

        Required for margin computation in pricelist applicability
        (JS and/or backend logic).
        """
        params = super()._loader_params_product_product()
        search_params = params.setdefault("search_params", {})
        fields = search_params.setdefault("fields", [])

        if "standard_price" not in fields:
            fields.append("standard_price")

        return params

    # -------------------------------------------------------------------------
    # POS PRICELIST ITEM ENRICHMENT
    # -------------------------------------------------------------------------
    def _get_pos_ui_product_pricelist_item(self, params):
        """
        Inject margin fields into POS pricelist items.

        Rules:
        - NO business logic here
        - NO per-item SQL
        - Pure data enrichment
        - Cache-backed & company-safe
        """
        items = super()._get_pos_ui_product_pricelist_item(params)
        if not items:
            return items

        item_count = len(items)
        if item_count > _MAX_PRICELIST_ITEMS:
            _logger.warning(
                "POS loading unusually high number of pricelist items: %s",
                item_count,
            )

        start = time.perf_counter()

        # Always resolve company safely
        company_id = self.company_id.id or self.env.company.id

        # Cached margin map (1 entry per company)
        margin_map = (
            self.env["product.pricelist.item"]
            ._get_margin_map(company_id)
        )

        # Attach margin fields (hot path: pure dict lookup)
        for item in items:
            margins = margin_map.get(item["id"])
            if margins:
                item["margin_percentage_from"] = margins[0]
                item["margin_percentage_to"] = margins[1]
            else:
                item["margin_percentage_from"] = 0.0
                item["margin_percentage_to"] = 0.0

        elapsed_ms = (time.perf_counter() - start) * 1000
        if elapsed_ms > _SLOW_LOG_THRESHOLD_MS:
            _logger.info(
                "POS pricelist margin enrichment: %s items in %.1f ms (company=%s)",
                item_count,
                elapsed_ms,
                company_id,
            )

        return items
