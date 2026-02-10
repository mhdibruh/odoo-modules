# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class StockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    transfer_count = fields.Integer(
        string='Transferts à Traiter',
        compute='_compute_transfer_count',
        store=False,
        help='Number of internal transfers to process from this warehouse'
    )
    
    receipt_picking_count = fields.Integer(
        string='Demandes (Livraison)',
        compute='_compute_delivery_picking_count',
        store=False,
        help='Number of delivery pickings (outgoing) to process for this warehouse (when it is the sender)'
    )

    iwt_auto_confirm_delay_hours = fields.Float(
        string='Heure auto-confirm IWT',
        help=(
            "Heure de la journée (format HH:MM, ex: 14:00). "
            "À partir de cette heure, les transferts inter-entrepôts en brouillon pour cet entrepôt "
            "seront automatiquement confirmés (En attente)."
        ),
    )

    def _compute_transfer_count(self):
        """Compute count of internal transfers to process from this warehouse.
        
        Counts transfers where:
        - This warehouse is the source (warehouse_id)
        - State is in ['draft', 'confirmed', 'in_transit']
        
        Optimized for performance with read_group.
        """
        # Initialize all to 0
        for warehouse in self:
            warehouse.transfer_count = 0
        
        # Count transfers per warehouse using read_group for optimal performance
        Transfer = self.env['inter.warehouse.transfer']
        result = Transfer.read_group(
            [
                ('warehouse_id', 'in', self.ids),
                ('state', 'in', ['draft', 'confirmed', 'in_transit']),
            ],
            ['warehouse_id'],
            ['warehouse_id']
        )
        
        # Map warehouse_id to count
        count_by_warehouse = {}
        for r in result:
            if r.get('warehouse_id'):
                wh_id = r['warehouse_id'][0]
                count_by_warehouse[wh_id] = r.get('warehouse_id_count', 0)
        
        for warehouse in self:
            warehouse.transfer_count = count_by_warehouse.get(warehouse.id, 0)

    def _compute_delivery_picking_count(self):
        """Compute count of delivery pickings (outgoing) to process for this warehouse.
        
        Counts delivery pickings (outgoing) that are:
        - Linked to transfers where this warehouse is the sender (dest_warehouse_id)
        - The picking_id (delivery picking) is created in this warehouse (the sender)
        - Not yet done or cancelled
        
        Example: If transfer is from warehouse#3 to warehouse#1:
        - warehouse#3 (dest_warehouse_id) will have a demande (delivery picking)
        - warehouse#1 (warehouse_id) will receive the goods
        
        Optimized for performance with read_group.
        """
        # Initialize all to 0
        for warehouse in self:
            warehouse.receipt_picking_count = 0
        
        # Find all transfers where this warehouse is the sender (dest_warehouse_id)
        # and get their delivery pickings (picking_id)
        # Note: dest_warehouse_id in transfer = the sending warehouse (PUSH), not the receiver
        transfers = self.env['inter.warehouse.transfer'].search([
            ('dest_warehouse_id', 'in', self.ids),
            ('picking_id', '!=', False),
        ])
        
        if not transfers:
            return
        
        # Get all delivery picking IDs
        delivery_picking_ids = transfers.mapped('picking_id').ids
        
        # Count pickings per warehouse using read_group for optimal performance
        # Filter by picking_type warehouse and code
        Picking = self.env['stock.picking']
        result = Picking.read_group(
            [
                ('id', 'in', delivery_picking_ids),
                ('state', 'not in', ['done', 'cancel']),
                ('picking_type_id.code', '=', 'outgoing'),
            ],
            ['picking_type_id'],
            ['picking_type_id']
        )
        
        # OPTIMIZATION: Batch load all picking types to avoid N+1 queries
        picking_type_ids = [r['picking_type_id'][0] for r in result if r.get('picking_type_id')]
        picking_types = {pt.id: pt for pt in self.env['stock.picking.type'].browse(picking_type_ids)} if picking_type_ids else {}
        
        # Map warehouse_id to count
        count_by_warehouse = {}
        for r in result:
            if r.get('picking_type_id'):
                picking_type_id = r['picking_type_id'][0]
                picking_type = picking_types.get(picking_type_id)
                if picking_type and picking_type.warehouse_id and picking_type.warehouse_id.id in self.ids:
                    wh_id = picking_type.warehouse_id.id
                    count_by_warehouse[wh_id] = count_by_warehouse.get(wh_id, 0) + r.get('picking_type_id_count', 0)
        
        for warehouse in self:
            warehouse.receipt_picking_count = count_by_warehouse.get(warehouse.id, 0)

    def action_view_transfers(self):
        """Action to view internal transfers for this warehouse"""
        self.ensure_one()
        # Return a dedicated action with explicit `views` so the JS action service
        # can preprocess it safely (some Odoo builds expect `views` to be set).
        return {
            'type': 'ir.actions.act_window',
            'name': _('Transferts'),
            'res_model': 'inter.warehouse.transfer',
            'view_mode': 'tree,form',
            'views': [(False, 'list'), (False, 'form')],
            'domain': [('warehouse_id', '=', self.id)],
            'context': {
                # Ensure the form is editable (shows Save/Discard) when opening records.
                # Some parent actions may set create/edit to False in the context.
                'create': True,
                'edit': True,
                'default_warehouse_id': self.id,
                'default_state': 'draft',
                # Keep the "À traiter" filter enabled by default, but users can remove it.
                'search_default_to_process': 1,
                # Open forms directly in edit mode so route can be adjusted until confirmation.
                'form_view_initial_mode': 'edit',
            },
            'target': 'current',
        }

    def action_view_receipt_pickings(self):
        """Action to view "demandes" pickings for this warehouse.
        
        Shows pickings linked to transfers where this warehouse is the sender (dest_warehouse_id).
        In real inter-warehouse setups these are typically INTERNAL transfers (code='internal'),
        but we also allow outgoing for legacy configurations.
        
        Example: If transfer is from warehouse#3 to warehouse#1:
        - Clicking "demandes" in warehouse#3 shows delivery pickings from warehouse#3
        """
        self.ensure_one()
        transfers = self.env['inter.warehouse.transfer'].search([
            ('dest_warehouse_id', '=', self.id),
            ('picking_id', '!=', False),
        ])

        picking_ids = transfers.mapped('picking_id').ids

        # Return action (even if empty list, so user sees the picking list view).
        # Do NOT hide done pickings: users can filter in the picking search view.
        domain = [('id', 'in', picking_ids)] if picking_ids else [('id', '=', False)]
        domain += [
            ('picking_type_id.warehouse_id', '=', self.id),
            ('picking_type_id.code', 'in', ['internal', 'outgoing']),
        ]

        return {
            'type': 'ir.actions.act_window',
            'name': _('Demandes'),
            'res_model': 'stock.picking',
            'view_mode': 'tree,form',
            'views': [(False, 'list'), (False, 'form')],
            'domain': domain,
            'context': {},
            'target': 'current',
        }

    def action_new_transfer(self):
        """Open a new transfer form prefilled with this warehouse (fast UX: 1 click)."""
        self.ensure_one()
        
        action = self.env['ir.actions.act_window']._for_xml_id('inter_warehouse_transfert.action_inter_warehouse_transfer')
        action.update({
            'views': [(self.env.ref('inter_warehouse_transfert.view_inter_warehouse_transfer_form').id, 'form')],
            'view_mode': 'form',
            'target': 'current',
            'domain': [],
            'context': {
                'create': True,
                'edit': True,
                'default_warehouse_id': self.id,
                'default_state': 'draft',
                'form_view_initial_mode': 'edit',
            },
        })
        return action
