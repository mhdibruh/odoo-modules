# -*- coding: utf-8 -*-
from odoo import models


class PosSession(models.Model):
    _inherit = "pos.session"

    def _loader_params_product_pricelist(self):
        """
        Odoo 16 hook used by load_pos_data() to decide which pricelists to load.
        Load all active pricelists for the session company (+ global ones).
        """
        params = super()._loader_params_product_pricelist()
        params["search_params"]["domain"] = [
            ("active", "=", True),
            ("company_id", "in", [False, self.config_id.company_id.id]),
        ]
        return params

    def _pos_data_process(self, loaded_data):
        """
        Runs after all models are loaded.
        Reuse already-loaded pricelists to set pos.config.available_pricelist_ids
        without performing extra queries.
        """
        super()._pos_data_process(loaded_data)

        pricelists = loaded_data.get("product.pricelist") or []
        config = loaded_data.get("pos.config")
        if isinstance(config, dict):
            config["available_pricelist_ids"] = [p["id"] for p in pricelists]
