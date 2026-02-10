from odoo import models


class ProductProduct(models.Model):
    _inherit = "product.product"

    def action_view_stock_by_warehouse(self):
        """Open wizard to display stock by warehouse for this variant."""
        self.ensure_one()

        wizard = (
            self.env["product.stock.warehouse.wizard"]
            .with_context(active_model="product.product", active_id=self.id)
            .create({})
        )

        return {
            "name": "Stock by Warehouse",
            "type": "ir.actions.act_window",
            "res_model": "product.stock.warehouse.wizard",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
        }

class ProductTemplate(models.Model):
    _inherit = "product.template"

    def action_view_stock_by_warehouse(self):
        """Open wizard to display stock by warehouse for the first variant."""
        self.ensure_one()
        product = self.product_variant_ids[:1]
        if not product:
            return False

        wizard = (
            self.env["product.stock.warehouse.wizard"]
            .with_context(active_model="product.template", active_id=self.id)
            .create({})
        )

        return {
            "name": "Stock by Warehouse",
            "type": "ir.actions.act_window",
            "res_model": "product.stock.warehouse.wizard",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
        }