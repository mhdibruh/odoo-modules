# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_compare


class InterWarehouseTransferLine(models.Model):
    _name = 'inter.warehouse.transfer.line'
    _description = 'Internal Warehouse Transfer Line'
    _order = 'transfer_id, sequence, id'

    transfer_id = fields.Many2one(
        'inter.warehouse.transfer',
        string='Transfer',
        required=True,
        ondelete='cascade',
        index=True
    )
    sequence = fields.Integer(
        string='Sequence',
        default=10,
        help='Sequence for ordering lines'
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        required=True,
        domain="[('type', '=', 'product')]",
        index=True,
        ondelete='restrict',
        tracking=True
    )
    product_qty_available = fields.Float(
        string='Qté disponible (réapprovisionnement)',
        compute='_compute_product_qty_available',
        digits='Product Unit of Measure',
        help='Quantité disponible dans l\'entrepôt de réapprovisionnement (dest_warehouse_id)'
    )
    product_qty_available_dest = fields.Float(
        string='Qté disponible (source)',
        compute='_compute_product_qty_available_dest',
        digits='Product Unit of Measure',
        help='Quantité disponible dans l\'entrepôt source (warehouse_id)'
    )
    quantity = fields.Float(
        string='Quantity',
        required=True,
        digits='Product Unit of Measure',
        default=1.0,
        tracking=True
    )
    comment = fields.Text(
        string='Commentaire',
        help='Commentaire spécifique pour ce produit dans le transfert'
    )
    move_id = fields.Many2one(
        'stock.move',
        string='Mouvement de stock',
        readonly=True,
        copy=False,
        index=True,
        ondelete='set null',
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        related='transfer_id.company_id',
        store=True,
        readonly=True
    )

    @api.onchange('transfer_id')
    def _onchange_transfer_id(self):
        """Update product domain when transfer changes - ONLY products from dest_warehouse_id"""
        if not self.transfer_id:
            return {'domain': {'product_id': [('id', '=', False)]}}
        # Force recomputation of allowed_product_ids
        self.transfer_id._compute_allowed_product_ids()
        product_ids = self.transfer_id.allowed_product_ids.ids if self.transfer_id.allowed_product_ids else []
        
        # STRICT: only products that have stock in the replenishment warehouse (dest_warehouse_id)
        if product_ids:
            return {'domain': {'product_id': [('id', 'in', product_ids)]}}
        # No stock in replenishment warehouse -> no selectable products
        return {'domain': {'product_id': [('id', '=', False)]}}

    @api.depends('transfer_id.dest_warehouse_id', 'product_id')
    def _compute_product_qty_available(self):
        """Compute available quantity in replenishment warehouse (dest_warehouse_id).
        
        CRITICAL: This is the quantity in dest_warehouse_id (THE OTHER WAREHOUSE),
        NOT the source warehouse (warehouse_id).
        
        Performance: batch per warehouse location using read_group on stock.quant.
        """
        # Initialize to 0
        for line in self:
            line.product_qty_available = 0.0

        # Group lines by dest_warehouse_id location to batch queries
        lines_by_location = {}
        for line in self:
            transfer = line.transfer_id
            if not transfer or not transfer.dest_warehouse_id or not line.product_id:
                continue
            # Use dest_warehouse_id (THE OTHER WAREHOUSE that supplies products)
            # Use sudo to bypass warehouse access rules safely; we only need the stock location id.
            wh = transfer.dest_warehouse_id.sudo()
            if not wh or not wh.lot_stock_id:
                continue
            location = wh.lot_stock_id
            lines_by_location.setdefault(location.id, []).append(line)

        if not lines_by_location:
            return

        # Batch query: get quantities for all products in all locations at once
        Quant = self.env['stock.quant'].sudo()
        for location_id, lines in lines_by_location.items():
            product_ids = list({l.product_id.id for l in lines if l.product_id})
            if not product_ids:
                continue

            # Single optimized query for all products in this location
            domain = [
                ('location_id', 'child_of', location_id),
                ('product_id', 'in', product_ids),
            ]
            grouped = Quant.read_group(domain, ['product_id', 'quantity:sum'], ['product_id'])
            qty_by_product = {g['product_id'][0]: g['quantity'] for g in grouped if g.get('product_id')}

            # Assign quantities
            for line in lines:
                line.product_qty_available = qty_by_product.get(line.product_id.id, 0.0)

    @api.depends('transfer_id.warehouse_id', 'product_id')
    def _compute_product_qty_available_dest(self):
        """Compute available quantity in source warehouse (warehouse_id).
        
        This shows the quantity available in the source warehouse that will receive the products.
        Performance: batch per warehouse location using read_group on stock.quant.
        """
        # Initialize to 0
        for line in self:
            line.product_qty_available_dest = 0.0

        # Group lines by warehouse_id location to batch queries
        lines_by_location = {}
        for line in self:
            transfer = line.transfer_id
            if not transfer or not transfer.warehouse_id or not line.product_id:
                continue
            # Use warehouse_id (SOURCE WAREHOUSE that receives products)
            wh = transfer.warehouse_id
            if not wh or not wh.lot_stock_id:
                continue
            location = wh.lot_stock_id
            lines_by_location.setdefault(location.id, []).append(line)

        if not lines_by_location:
            return

        # Batch query: get quantities for all products in all locations at once
        Quant = self.env['stock.quant'].sudo()
        for location_id, lines in lines_by_location.items():
            product_ids = list({l.product_id.id for l in lines if l.product_id})
            if not product_ids:
                continue

            # Single optimized query for all products in this location
            domain = [
                ('location_id', 'child_of', location_id),
                ('product_id', 'in', product_ids),
            ]
            grouped = Quant.read_group(domain, ['product_id', 'quantity:sum'], ['product_id'])
            qty_by_product = {g['product_id'][0]: g['quantity'] for g in grouped if g.get('product_id')}

            # Assign quantities
            for line in lines:
                line.product_qty_available_dest = qty_by_product.get(line.product_id.id, 0.0)

    @api.constrains('quantity', 'product_qty_available')
    def _check_quantity(self):
        """Ensure quantity doesn't exceed available quantity in dest_warehouse_id (THE OTHER WAREHOUSE)"""
        precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
        for line in self:
            if float_compare(
                line.quantity, 
                line.product_qty_available, 
                precision_digits=precision
            ) > 0:
                raise ValidationError(
                    _('La quantité à transférer (%s) dépasse la quantité disponible (%s) dans l\'entrepôt de réapprovisionnement pour le produit %s.')
                    % (line.quantity, line.product_qty_available, line.product_id.display_name)
                )

    @api.constrains('product_id', 'transfer_id', 'transfer_id.dest_warehouse_id')
    def _check_product_in_source(self):
        """Hard security/business rule: selected product must exist in dest_warehouse_id (qty > 0).
        
        Products come from dest_warehouse_id (THE OTHER WAREHOUSE), not warehouse_id (source warehouse).
        UI domain can be bypassed (imports/API), so we enforce it here.
        """
        for line in self:
            transfer = line.transfer_id
            if not transfer or not transfer.dest_warehouse_id or not line.product_id:
                continue
            # allowed_product_ids is computed from stock.quant (qty > 0 in dest_warehouse_id location)
            if line.product_id.id not in transfer.allowed_product_ids.ids:
                raise ValidationError(
                    _("Le produit '%s' n'est pas disponible dans l'entrepôt de réapprovisionnement '%s'.")
                    % (line.product_id.display_name, transfer.dest_warehouse_id.sudo().display_name)
                )

    @api.onchange('product_id')
    def _onchange_product_id(self):
        """Reset quantity when product changes and force recomputation of quantities"""
        if self.product_id:
            self.quantity = 1.0
            # Force recomputation of quantities
            self._compute_product_qty_available()
            self._compute_product_qty_available_dest()

    # No extra chatter logging on create / write / unlink.