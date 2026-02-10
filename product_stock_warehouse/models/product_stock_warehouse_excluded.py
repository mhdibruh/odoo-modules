# -*- coding: utf-8 -*-

from odoo import api, fields, models


class ProductStockWarehouseExcludedLocationWizard(models.TransientModel):
    _name = "product.stock.warehouse.excluded.location.wizard"
    _description = "Emplacements exclus du calcul de stock"

    product_id = fields.Many2one(
        "product.product",
        string="Article",
        readonly=True,
    )
    excluded_location_ids = fields.One2many(
        "product.stock.warehouse.excluded.location.line",
        "wizard_id",
        string="Emplacements exclus",
    )

    @api.model
    def default_get(self, fields_list):
        """Pré-remplir uniquement l'article, laisser les lignes vides (saisie manuelle)."""
        res = super().default_get(fields_list)

        active_product = self.env["product.product"].browse(
            self.env.context.get("default_product_id")
        )
        if active_product and active_product.exists():
            res["product_id"] = active_product.id

        return res


class ProductStockWarehouseExcludedLocationLine(models.TransientModel):
    _name = "product.stock.warehouse.excluded.location.line"
    _description = "Ligne d'emplacement exclu"

    wizard_id = fields.Many2one(
        "product.stock.warehouse.excluded.location.wizard",
        string="Assistant",
        required=True,
        ondelete="cascade",
    )
    warehouse_name = fields.Char(string="Entrepôt")
    location_name = fields.Char(string="Emplacement")
    usage = fields.Selection(
        [
            ("supplier", "Fournisseur"),
            ("view", "Vue"),
            ("internal", "Interne"),
            ("customer", "Client"),
            ("inventory", "Inventaire"),
            ("production", "Production"),
            ("transit", "Transit"),
        ],
        string="Type",
    )
    scrap_location = fields.Boolean(string="Rebut", readonly=True)

