# -*- coding: utf-8 -*-

from odoo import api, fields, models

class ProductStockWarehouseWizard(models.TransientModel):
    _name = 'product.stock.warehouse.wizard'
    _description = 'Assistant stock par entrepôt'

    product_id = fields.Many2one(
        'product.product',
        string='Article',
        required=True,
        readonly=True,
    )
    warehouse_stock_ids = fields.One2many(
        'product.stock.warehouse.wizard.line',
        'wizard_id',
        string='Stocks par entrepôt',
        readonly=True,
    )

    @api.model
    def default_get(self, fields_list):
        """Compute warehouse stock for the active product."""
        res = super().default_get(fields_list)

        # Resolve product from context (supports both template + variant)
        active_model = self.env.context.get("active_model")
        active_id = self.env.context.get("active_id")

        product = False
        if active_model == "product.template" and active_id:
            template = self.env["product.template"].browse(active_id)
            product = template.product_variant_ids[:1]
        elif active_model == "product.product" and active_id:
            product = self.env["product.product"].browse(active_id)

        if not product or not product.exists():
            return res

        res["product_id"] = product.id

        cr = self.env.cr

        # Companies: priority to allowed_company_ids, then product company, then current company
        ctx_company_ids = self.env.context.get("allowed_company_ids") or []
        if isinstance(ctx_company_ids, int):
            ctx_company_ids = [ctx_company_ids]
        company_ids = ctx_company_ids or [product.company_id.id or self.env.company.id]

        cr.execute(
            """
            SELECT
                w.id   AS warehouse_id,
                w.name AS warehouse_name,
                COALESCE(SUM(q.quantity), 0) AS qty,
                COALESCE(SUM(q.reserved_quantity), 0) AS reserved_qty
            FROM stock_warehouse w
            JOIN stock_location lot_stock
                ON lot_stock.id = w.lot_stock_id
            LEFT JOIN stock_quant q
                ON q.location_id = lot_stock.id
                AND q.product_id = %s
                AND q.owner_id IS NULL
                AND q.package_id IS NULL
            WHERE w.active = true
            AND w.lot_stock_id IS NOT NULL
            AND w.company_id = ANY(%s::int[])
            GROUP BY w.id, w.name
            ORDER BY w.name
            """,
            (product.id, list(company_ids)),
        )

        warehouse_stock_lines = []
        for warehouse_id, warehouse_name, qty, reserved_qty in cr.fetchall():
            qty = max(qty or 0.0, 0.0)
            reserved_qty = max(reserved_qty or 0.0, 0.0)
            display_quantity = "5+" if qty > 5.0 else str(int(qty))

            warehouse_stock_lines.append(
                (
                    0,
                    0,
                    {
                        "warehouse_name": warehouse_name,
                        "quantity": qty,
                        "reserved_qty": reserved_qty,
                        "display_quantity": display_quantity,
                    },
                )
            )

        res["warehouse_stock_ids"] = warehouse_stock_lines
        return res

    def action_view_excluded_locations(self):
        """Ouvrir un popup listant les emplacements exclus du calcul."""
        self.ensure_one()
        wizard = self.env["product.stock.warehouse.excluded.location.wizard"].with_context(
            default_product_id=self.product_id.id,
            allowed_company_ids=self.env.context.get("allowed_company_ids"),
        ).create({})

        return {
            "name": "Emplacements exclus",
            "type": "ir.actions.act_window",
            "res_model": "product.stock.warehouse.excluded.location.wizard",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
        }


class ProductStockWarehouseWizardLine(models.TransientModel):
    _name = 'product.stock.warehouse.wizard.line'
    _description = 'Ligne de stock par entrepôt'

    wizard_id = fields.Many2one(
        'product.stock.warehouse.wizard',
        string='Assistant',
        required=True,
        ondelete='cascade',
    )
    warehouse_name = fields.Char(
        string='Entrepôt',
        readonly=True,
    )
    quantity = fields.Float(
        string='Quantité',
        readonly=True,
        digits='Product Unit of Measure',
    )
    reserved_qty = fields.Float(
        string='Réservé',
        readonly=True,
        digits='Product Unit of Measure',
    )
    display_quantity = fields.Char(
        string='Stock',
        readonly=True,
    )