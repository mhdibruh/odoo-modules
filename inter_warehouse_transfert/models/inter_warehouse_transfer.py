# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError, AccessError
from odoo.tools.misc import clean_context
from datetime import datetime, time
import logging

_logger = logging.getLogger(__name__)


class InterWarehouseTransfer(models.Model):
    _name = 'inter.warehouse.transfer'
    _description = 'Transfert Inter-Entrepôts'
    _order = 'create_date desc, id desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string='Référence',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
        tracking=True
    )
    warehouse_id = fields.Many2one(
        'stock.warehouse',
        string='Entrepôt source',
        required=True,
        tracking=True,
        index=True,
        ondelete='restrict',
        help="Entrepôt source (celui cliqué dans le Kanban) - celui qui réapprovisionne (PULL)."
    )
    route_id = fields.Many2one(
        'stock.route',
        string='Route de réapprovisionnement',
        required=True,
        tracking=True,
        index=True,
        ondelete='restrict',
        domain="[('id', 'in', allowed_route_ids)]",
        help="Route de réapprovisionnement - Route qui permet à l'entrepôt source de réapprovisionner depuis l'entrepôt destination."
    )
    allowed_route_ids = fields.Many2many(
        'stock.route',
        string='Routes autorisées',
        compute='_compute_allowed_route_ids',
        store=False,
        help='Routes de réapprovisionnement possibles pour cet entrepôt source.'
    )
    dest_warehouse_id = fields.Many2one(
        'stock.warehouse',
        string='Entrepôt de réapprovisionnement',
        compute='_compute_dest_warehouse_from_route',
        store=True,
        readonly=True,
        help="Entrepôt de réapprovisionnement (PUSH) - celui qui fournit les produits pour réapprovisionner l'entrepôt source."
    )
    company_id = fields.Many2one(
        'res.company',
        string='Société',
        related='warehouse_id.company_id',
        store=True,
        readonly=True,
        index=True
    )
    state = fields.Selection(
        [
            ('draft', 'Brouillon'),
            ('confirmed', 'En attente'),
            ('in_transit', 'En transit'),
            ('done', 'Terminé'),
            ('cancel', 'Annulé')
        ],
        string='Statut',
        default='draft',
        tracking=True,
        index=True,
        required=True
    )
    transfer_line_ids = fields.One2many(
        'inter.warehouse.transfer.line',
        'transfer_id',
        string='Lignes',
        required=True
    )
    date = fields.Datetime(
        string='Date',
        default=fields.Datetime.now,
        required=True,
        tracking=True,
        index=True
    )
    date_done = fields.Datetime(
        string='Date de fin',
        readonly=True,
        tracking=False
    )
    user_id = fields.Many2one(
        'res.users',
        string='Responsable',
        default=lambda self: self.env.user,
        tracking=True,
        index=True
    )
    note = fields.Text(string='Notes')
    picking_id = fields.Many2one(
        'stock.picking',
        string='Bon de livraison',
        readonly=True,
        copy=False,
        index=True,
        ondelete='set null',
        help="Bon de livraison créé lors de l'envoi (depuis l'entrepôt source)."
    )
    receipt_picking_id = fields.Many2one(
        'stock.picking',
        string='Bon de réception',
        readonly=True,
        copy=False,
        index=True,
        ondelete='set null',
        help="Bon de réception créé dans l'entrepôt destination."
    )
    picking_state = fields.Selection(related='picking_id.state', string='État du bon de livraison', readonly=True, tracking=False)
    receipt_picking_state = fields.Selection(related='receipt_picking_id.state', string='État du bon de réception', readonly=True, tracking=False)
    
    # Trigger field to auto-sync state from picking states
    _picking_state_trigger = fields.Boolean(
        compute='_compute_auto_state_from_pickings',
        store=True,
        help="Technical field to trigger state sync when pickings change"
    )

    @api.depends('picking_id.state', 'receipt_picking_id.state')
    def _compute_auto_state_from_pickings(self):
        """Auto-update transfer state based on picking states.
        
        Flow:
        - Brouillon (draft): initial state, can edit everything
        - En attente (confirmed): pickings created, waiting for validation
        - En transit (in_transit): bon de livraison validated (done)
        - Terminé (done): both bon de livraison AND bon de réception validated (done)
        
        Additional behaviour:
        - When the delivery picking is validated (done), automatically set the
          reception picking to Ready (assigned) by calling action_assign(),
          so receptionists can process it immediately.
        """
        for transfer in self:
            transfer._picking_state_trigger = False  # Dummy value
            
            # Only auto-update if in 'confirmed' or 'in_transit' state
            if transfer.state not in ('confirmed', 'in_transit'):
                continue
            
            delivery_done = transfer.picking_id and transfer.picking_id.state == 'done'
            receipt_done = transfer.receipt_picking_id and transfer.receipt_picking_id.state == 'done'
            
            # If delivery is done and receipt exists but is still waiting, reserve it so it becomes "Prêt"
            if (
                delivery_done
                and transfer.receipt_picking_id
                and transfer.receipt_picking_id.state in ('waiting', 'confirmed')
            ):
                try:
                    transfer.receipt_picking_id.action_assign()
                except Exception:
                    # We don't block the state sync if reservation fails for some reason
                    _logger.exception(
                        "Failed to auto-assign reception picking %s for transfer %s",
                        transfer.receipt_picking_id.name,
                        transfer.name,
                    )
            
            # Both done → Terminé
            if delivery_done and receipt_done:
                transfer.state = 'done'
                transfer.date_done = fields.Datetime.now()
            # Only delivery done → En transit
            elif delivery_done and transfer.state == 'confirmed':
                transfer.state = 'in_transit'

    allowed_product_ids = fields.Many2many(
        'product.product',
        string='Produits disponibles (réapprovisionnement)',
        compute='_compute_allowed_product_ids',
        store=False,
        help="Produits disponibles dans l'entrepôt de réapprovisionnement (dest_warehouse_id, quantité > 0)."
    )

    @api.depends('warehouse_id')
    def _compute_allowed_route_ids(self):
        """Compute allowed replenishment routes for the current warehouse.

        Functional rule (what the user expects):
        - For warehouse W, show all "replenish from" routes whose *name* starts with:
          - "<W>: Supply Product from ..."        (English DBs)
          - "<W>: Réapprovisionner le produit depuis ..."   (French, no space before colon)
          - "<W> : Réapprovisionner le produit depuis ..."  (French, with space before colon)

        Technical note:
        - We intentionally do NOT filter by stock.rule / picking_type here anymore, because
          some databases reuse routes or configure rules differently while keeping the
          standard naming. Structural consistency is validated later by _check_route().
        """
        Route = self.env['stock.route'].sudo()

        # OPTIMIZATION: batch routes search per company to avoid 1 query per transfer
        # Key: company_id (or 0 for no company) -> route recordset
        routes_by_company = {}

        # Precompute route sets per company
        company_ids = set()
        for transfer in self:
            if transfer.warehouse_id:
                comp_id = transfer.warehouse_id.company_id.id or 0
                company_ids.add(comp_id)

        for comp_id in company_ids:
            if comp_id:
                domain = [
                    '|',
                    ('company_id', '=', False),
                    ('company_id', '=', comp_id),
                ]
            else:
                domain = [('company_id', '=', False)]
            routes_by_company[comp_id] = Route.search(domain)

        for transfer in self:
            if not transfer.warehouse_id:
                transfer.allowed_route_ids = [(6, 0, [])]
                continue

            comp_id = transfer.warehouse_id.company_id.id or 0
            routes = routes_by_company.get(comp_id, Route.browse())
            wh = transfer.warehouse_id
            wh_name = (wh.name or '').strip()
            # OPTIMIZATION: Cache prefixes to avoid string formatting in loop
            english_prefix = '%s: Supply Product from ' % wh_name
            french_prefix_no_space = '%s: Réapprovisionner le produit depuis ' % wh_name
            french_prefix_with_space = '%s : Réapprovisionner le produit depuis ' % wh_name

            valid_route_ids = []
            # OPTIMIZATION: Use list comprehension for better performance
            for route in routes:
                route_name = route.name or ''
                # Use a strict name prefix to identify the correct direction:
                # Examples for warehouse "CITY MARRAKECH":
                #   "CITY MARRAKECH: Supply Product from CITY AGADIR"
                #   "CITY MARRAKECH : Réapprovisionner le produit depuis CITY AGADIR"
                if (route_name.startswith(english_prefix) or
                        route_name.startswith(french_prefix_no_space) or
                        route_name.startswith(french_prefix_with_space)):
                    valid_route_ids.append(route.id)

            transfer.allowed_route_ids = [(6, 0, valid_route_ids)]

    @api.onchange('warehouse_id')
    def _onchange_warehouse_id_filter_routes(self):
        """When warehouse changes, clear route and dependent fields if invalid."""
        # allowed_route_ids will be recomputed automatically via depends
        if not self.warehouse_id:
            self.route_id = False
            self.dest_warehouse_id = False
            self.allowed_product_ids = [(6, 0, [])]
            return

        allowed_ids = self.allowed_route_ids.ids
        if self.route_id and self.route_id.id not in allowed_ids:
            # Clear route if no longer allowed
            self.route_id = False
            self.dest_warehouse_id = False
            self.allowed_product_ids = [(6, 0, [])]

        # If a valid route is already selected, recompute dest warehouse + products
        if self.route_id:
            self._compute_dest_warehouse_from_route()
            if self.dest_warehouse_id:
                self._compute_allowed_product_ids()
            else:
                self.allowed_product_ids = [(6, 0, [])]

    @api.depends('route_id', 'warehouse_id')
    def _compute_dest_warehouse_from_route(self):
        """Compute supplier warehouse (Entrepôt de réapprovisionnement) from the selected route.
        
        Standard Odoo replenishment route logic:
        - warehouse_id = entrepôt qui réapprovisionne (PULL) - celui cliqué dans le Kanban
        - dest_warehouse_id = entrepôt fournisseur (PUSH) - celui qui envoie les produits
        
        Route structure:
        - Rules pull FROM supplier warehouse TO receiver warehouse
        - location_src_id = emplacement source (d'où on tire) = entrepôt fournisseur
        - location_dest_id = emplacement destination (où on met) = entrepôt récepteur (ou transit)
        
        This method finds the warehouse that owns location_src_id of rules that deliver TO the receiver warehouse.
        """
        for transfer in self:
            if not transfer.route_id or not transfer.warehouse_id:
                transfer.dest_warehouse_id = False
                continue
            
            receiver_warehouse = transfer.warehouse_id
            receiver_warehouse_id = receiver_warehouse.id
            receiver_stock_location = receiver_warehouse.lot_stock_id
            if not receiver_stock_location:
                transfer.dest_warehouse_id = False
                continue
            
            # OPTIMIZATION: Cache rule_ids to avoid repeated access
            route_rules = transfer.route_id.rule_ids
            if not route_rules:
                transfer.dest_warehouse_id = False
                continue
            
            # Use only accessible fields (IDs and Many2one relations) without loading full records
            # This avoids access errors when user doesn't have access to locations in other warehouses
            supplier_warehouse = False
            
            # Method 1: Use picking_type_id.warehouse_id from rules (most reliable, no location access needed)
            # Find rules that deliver TO receiver warehouse by checking picking_type warehouse
            for rule in route_rules:
                # OPTIMIZATION: Cache attributes to avoid repeated access
                pt = rule.picking_type_id
                if not pt or not pt.warehouse_id or pt.warehouse_id.id != receiver_warehouse_id:
                    continue
                
                # This rule delivers to receiver warehouse
                # Now find the rule that goes FROM supplier warehouse TO this rule's source
                src_loc_id = rule.location_src_id.id if rule.location_src_id else None
                if not src_loc_id:
                        continue
                
                # OPTIMIZATION: Build lookup map once instead of nested loops
                # Map: location_dest_id -> rule with that destination
                dest_to_rule = {}
                src_to_rule = {}
                for r in route_rules:
                    if r.location_dest_id:
                        dest_to_rule[r.location_dest_id.id] = r
                    if r.location_src_id:
                        src_to_rule[r.location_src_id.id] = r
                
                # First, look for a rule whose DESTINATION is this rule's source location
                if src_loc_id in dest_to_rule:
                    src_rule = dest_to_rule[src_loc_id]
                    src_pt = src_rule.picking_type_id
                    if (src_pt and src_pt.warehouse_id and 
                            src_pt.warehouse_id.id != receiver_warehouse_id):
                        supplier_warehouse = src_pt.warehouse_id
                        break
                
                # If no supplier found via a transit rule, check for a direct rule
                if not supplier_warehouse and src_loc_id in src_to_rule:
                    src_rule = src_to_rule[src_loc_id]
                    src_pt = src_rule.picking_type_id
                    if (src_pt and src_pt.warehouse_id and 
                            src_pt.warehouse_id.id != receiver_warehouse_id):
                        supplier_warehouse = src_pt.warehouse_id
                        break
            
            # Method 2: Fallback - check picking_type warehouse directly (for routes with explicit warehouse assignment)
            if not supplier_warehouse:
                for rule in route_rules:
                    # Check propagate_warehouse_id (explicit inter-warehouse field)
                    if hasattr(rule, 'propagate_warehouse_id') and rule.propagate_warehouse_id:
                        if rule.propagate_warehouse_id.id != receiver_warehouse_id:
                            supplier_warehouse = rule.propagate_warehouse_id
                            break
                    # Check picking_type warehouse (may indicate source)
                    pt = rule.picking_type_id
                    if pt and pt.warehouse_id:
                        if pt.warehouse_id.id != receiver_warehouse_id:
                            supplier_warehouse = pt.warehouse_id
                    break
            
            transfer.dest_warehouse_id = supplier_warehouse

    @api.onchange('route_id')
    def _onchange_route_id(self):
        """Clear destination warehouse and recompute when route changes"""
        if self.route_id and self.warehouse_id:
            # Force recomputation
            self._compute_dest_warehouse_from_route()
            # Clear existing lines if dest_warehouse changed
            if self.transfer_line_ids:
                for line in self.transfer_line_ids:
                    # Do not aggressively clear products here: some databases restrict supplier warehouse access,
                    # which can prevent computing allowed_product_ids in onchange. We'll validate on confirmation.
                    continue
        else:
            self.dest_warehouse_id = False
            self.allowed_product_ids = [(6, 0, [])]
        return {}
    
    @api.onchange('dest_warehouse_id')
    def _onchange_dest_warehouse_id(self):
        """When dest_warehouse changes, recompute allowed products"""
        self._compute_allowed_product_ids()
        # Clear invalid products from lines
        if self.transfer_line_ids:
            for line in self.transfer_line_ids:
                if line.product_id and line.product_id.id not in self.allowed_product_ids.ids:
                    line.product_id = False

    @api.depends('dest_warehouse_id', 'route_id')
    def _compute_allowed_product_ids(self):
        """Limit selectable products to products that exist (qty > 0) in dest_warehouse_id (THE OTHER WAREHOUSE).
        
        CRITICAL: Products must come from dest_warehouse_id (the OTHER warehouse that PUSHES products),
        NOT from warehouse_id (the source warehouse that PULLS products).
        
        Performance: single optimized read_group query per location.
        """
        for transfer in self:
            transfer.allowed_product_ids = [(6, 0, [])]

        # Group transfers by dest_warehouse_id location for batch processing
        transfers_by_location = {}
        for transfer in self:
            # CRITICAL: Products come from dest_warehouse_id (THE OTHER WAREHOUSE)
            if not transfer.dest_warehouse_id:
                continue
            # Use sudo to read the stock location of the supplier warehouse, bypassing
            # warehouse record rules safely (we only need the location id for stock.quant).
            wh = transfer.dest_warehouse_id.sudo()
            stock_loc = wh.lot_stock_id
            if not stock_loc:
                continue
            transfers_by_location.setdefault(stock_loc.id, []).append(transfer)

        if not transfers_by_location:
            return

        # Single optimized query per location
        Quant = self.env['stock.quant'].sudo()
        for location_id, transfers in transfers_by_location.items():
            # Get products with quantity > 0 in this location (THE OTHER WAREHOUSE)
            domain = [
                ('location_id', 'child_of', location_id),
                ('quantity', '>', 0),
            ]
            grouped = Quant.read_group(domain, ['product_id'], ['product_id'])
            product_ids = [g['product_id'][0] for g in grouped if g.get('product_id')]
            
            # Set products for all transfers with this location
            for transfer in transfers:
                if product_ids:
                    transfer.allowed_product_ids = [(6, 0, product_ids)]
                else:
                    transfer.allowed_product_ids = [(6, 0, [])]

    @api.constrains('warehouse_id', 'route_id', 'dest_warehouse_id')
    def _check_route(self):
        """Ensure the selected route is compatible with the transfer logic.

        Requirements:
        - The route must have at least one rule from dest_warehouse_id that goes to transit
        - The route must have at least one rule from transit that goes to warehouse_id
        
        Supports standard Odoo multi-step warehouse flows:
        - Réceptions: 1 step (direct), 2 steps (Input → Stock), 3 steps (Input → Quality → Stock)
        - Expéditions: 1 step (direct), 2 steps (Stock → Output → Delivery), 3 steps (Stock → Pack → Output → Delivery)
        
        Rules can be of type outgoing, incoming, or internal to support multi-step flows.
        """
        for transfer in self:
            if not transfer.route_id:
                raise ValidationError(_('Veuillez sélectionner une route.'))
            if not transfer.warehouse_id:
                raise ValidationError(_('Veuillez sélectionner un entrepôt source.'))
            if not transfer.dest_warehouse_id:
                raise ValidationError(_('La route sélectionnée ne permet pas de déterminer un entrepôt de réapprovisionnement valide.'))
            if transfer.warehouse_id == transfer.dest_warehouse_id:
                raise ValidationError(_('La route sélectionnée doit mener à un entrepôt différent de l\'entrepôt source.'))
            
            # If the user cannot read the supplier warehouse because of access rules,
            # we do not apply deep structural checks here to avoid AccessError popups.
            # Route configuration should be validated by a manager who has full access.
            try:
                transfer.dest_warehouse_id.check_access_rule('read')
            except AccessError:
                continue

            Location = self.env['stock.location']
            route_rules = transfer.route_id.rule_ids
            
            # Check that we have at least one rule from dest_warehouse_id that goes to transit
            outgoing_rule = False
            # And at least one rule from transit that goes to warehouse_id
            incoming_rule = False
            
            # Get warehouse view locations for child_of checks
            dest_view_loc = getattr(transfer.dest_warehouse_id, 'view_location_id', False) or transfer.dest_warehouse_id.lot_stock_id
            receiver_view_loc = getattr(transfer.warehouse_id, 'view_location_id', False) or transfer.warehouse_id.lot_stock_id
            
            for rule in route_rules:
                if not rule.picking_type_id or not rule.location_src_id or not rule.location_dest_id:
                    continue
                
                picking_type = rule.picking_type_id
                
                # Delivery rule: from source warehouse (dest_warehouse_id) to transit
                # Can be outgoing, incoming, or internal - supports multi-step flows
                if picking_type.warehouse_id == transfer.dest_warehouse_id:
                    # Source must be from the supplier warehouse (stock, input, output, pack, etc.)
                    src_in_warehouse = (
                        rule.location_src_id.id == transfer.dest_warehouse_id.lot_stock_id.id
                        or (dest_view_loc and Location.search_count([
                            ('id', '=', rule.location_src_id.id),
                            ('id', 'child_of', dest_view_loc.id)
                        ]) > 0)
                    )
                    # Destination should be transit
                    if src_in_warehouse and rule.location_dest_id.usage == 'transit':
                        outgoing_rule = True
                
                # Receipt rule: from transit to destination warehouse (warehouse_id)
                # Can be outgoing, incoming, or internal - supports multi-step flows
                if picking_type.warehouse_id == transfer.warehouse_id:
                    # Source must be transit
                    # Destination must be in the receiver warehouse (stock, input, output, pack, etc.)
                    dst_in_warehouse = (
                        rule.location_dest_id.id == transfer.warehouse_id.lot_stock_id.id
                        or (receiver_view_loc and Location.search_count([
                            ('id', '=', rule.location_dest_id.id),
                            ('id', 'child_of', receiver_view_loc.id)
                        ]) > 0)
                    )
                    if rule.location_src_id.usage == 'transit' and dst_in_warehouse:
                        incoming_rule = True
            
            if not outgoing_rule:
                raise ValidationError(
                    _('La route "%s" doit avoir au moins une règle depuis l\'entrepôt de réapprovisionnement "%s" '
                      'vers un emplacement TRANSIT (peut être outgoing, incoming, ou internal pour les flux multi-étapes).')
                    % (transfer.route_id.name, transfer.dest_warehouse_id.name)
                )
            
            if not incoming_rule:
                raise ValidationError(
                    _('La route "%s" doit avoir au moins une règle depuis un emplacement TRANSIT '
                      'vers l\'entrepôt source "%s" (peut être outgoing, incoming, ou internal pour les flux multi-étapes).')
                    % (transfer.route_id.name, transfer.warehouse_id.name)
                )

    @api.constrains('transfer_line_ids')
    def _check_transfer_lines(self):
        """Ensure transfer has at least one line"""
        for transfer in self:
            if not transfer.transfer_line_ids:
                raise ValidationError(_('Transfer must have at least one product line.'))

    @api.model_create_multi
    def create(self, vals_list):
        """Generate sequence for transfer reference - batch compatible.
        """
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('inter.warehouse.transfer') or _('New')
        return super(InterWarehouseTransfer, self).create(vals_list)

    def action_confirm(self):
        """Confirm the transfer and create stock pickings automatically.
        
        This creates both delivery and receipt pickings based on the selected route.
        Supports standard Odoo multi-step warehouse flows:
        - Réceptions: 1 step (direct), 2 steps (Input → Stock), 3 steps (Input → Quality → Stock)
        - Expéditions: 1 step (direct), 2 steps (Stock → Output → Delivery), 3 steps (Stock → Pack → Output → Delivery)
        
        The route must have:
        - At least one rule from dest_warehouse_id to transit (can be outgoing, incoming, or internal)
        - At least one rule from transit to warehouse_id (can be outgoing, incoming, or internal)
        """
        for transfer in self:
            if transfer.state != 'draft':
                continue
            
            # Validate required fields
            if not transfer.transfer_line_ids:
                raise ValidationError(_("Vous devez ajouter au moins une ligne de produit."))
            if not transfer.warehouse_id or not transfer.route_id:
                raise ValidationError(_("Veuillez renseigner l'entrepôt source et la route."))
            if not transfer.dest_warehouse_id:
                raise ValidationError(_("La route sélectionnée ne permet pas de déterminer un entrepôt destination valide."))
            
            # Validate route structure (constraint should catch this, but double-check)
            # The constraint method handles multi-step flows, so we just ensure it passes
            # No need to duplicate the validation logic here
            
            # Create pickings via Odoo's replenishment system
            # This will automatically create both delivery and receipt pickings based on route rules
            # IMPORTANT:
            # Cross-warehouse logistics may involve warehouses the user cannot see due to
            # "Restrict Warehouse Access to Assigned" record rules. The operational logic
            # (creation of moves/pickings) must still run, so we execute it in sudo while
            # keeping the transfer itself under normal permissions.
            pickings = transfer.sudo()._create_replenishment_pickings()
            if pickings:
                if pickings.get('delivery_picking'):
                    transfer.picking_id = pickings['delivery_picking']
                if pickings.get('receipt_picking'):
                    transfer.receipt_picking_id = pickings['receipt_picking']
            
            # Set state to 'confirmed' (En attente) - waiting for pickings to be validated
            transfer.state = 'confirmed'
        return True

    def action_done(self):
        """Valider le bon de livraison puis terminer le transfert (uniquement si la réception est Terminée)."""
        StockMoveLine = self.env['stock.move.line']
        for transfer in self:
            if transfer.state != 'in_transit':
                continue

            if not transfer.picking_id:
                raise ValidationError(_("Aucun bon de livraison n'a été créé."))
            if not transfer.receipt_picking_id:
                raise ValidationError(_("Aucun bon de réception n'a été créé."))

            delivery = transfer.picking_id
            if delivery.state not in ('done', 'cancel'):
                # Try to reserve quantities first
                try:
                    delivery.action_assign()
                except Exception:
                    pass

                # Auto-fill qty_done only for non-tracked products
                for move in delivery.move_ids_without_package:
                    if move.quantity_done >= move.product_uom_qty:
                        continue
                    if move.product_id.tracking != 'none':
                        # For tracked products, user must set lots/serials
                        continue

                    if not move.move_line_ids:
                        StockMoveLine.create({
                            'picking_id': delivery.id,
                            'move_id': move.id,
                            'product_id': move.product_id.id,
                            'product_uom_id': move.product_uom.id,
                            'qty_done': move.product_uom_qty,
                            'location_id': move.location_id.id,
                            'location_dest_id': move.location_dest_id.id,
                            'company_id': transfer.company_id.id,
                        })
                    else:
                        # Fill existing move lines up to required quantity
                        remaining = move.product_uom_qty
                        for ml in move.move_line_ids:
                            if remaining <= 0:
                                break
                            qty = ml.reserved_uom_qty or 0
                            if qty <= 0:
                                continue
                            ml.qty_done = qty
                            remaining -= qty
                        if remaining > 0:
                            # Put remaining on first line (keeps UX simple)
                            move.move_line_ids[0].qty_done += remaining

                delivery.button_validate()

            # Do NOT allow completing the transfer until the receipt is done.
            if transfer.receipt_picking_id.state != 'done':
                raise ValidationError(
                    _("Vous ne pouvez pas terminer le transfert tant que le bon de réception n'est pas validé (Terminé).")
                )

            transfer.state = 'done'
            transfer.date_done = fields.Datetime.now()
        return True

    def action_cancel(self):
        """Cancel the transfer"""
        for transfer in self:
            if transfer.state == 'done':
                raise ValidationError(_('Cannot cancel a completed transfer.'))
            if transfer.picking_id and transfer.picking_id.state not in ('done', 'cancel'):
                transfer.picking_id.action_cancel()
            if transfer.receipt_picking_id and transfer.receipt_picking_id.state not in ('done', 'cancel'):
                transfer.receipt_picking_id.action_cancel()
            transfer.state = 'cancel'
        return True

    def action_draft(self):
        """Reset to draft"""
        for transfer in self:
            if transfer.picking_id and transfer.picking_id.state != 'cancel':
                raise ValidationError(_("Impossible de remettre en brouillon : un bon de livraison existe déjà."))
            if transfer.receipt_picking_id and transfer.receipt_picking_id.state != 'cancel':
                raise ValidationError(_("Impossible de remettre en brouillon : un bon de réception existe déjà."))
            transfer.state = 'draft'
        return True

    def _get_or_create_warehouse_partner(self, warehouse):
        """Get or create a partner for the warehouse.

        Used as the delivery address on pickings so that the delivery agent
        clearly sees *which warehouse* is the destination.
        """
        if hasattr(warehouse, 'partner_id') and warehouse.partner_id:
            return warehouse.partner_id
        
        Partner = self.env['res.partner']
        partner_name = _("Entrepôt %s") % warehouse.name
        partner = Partner.search([
            ('name', '=', partner_name),
            ('is_company', '=', True),
            ('supplier_rank', '=', 0),
            ('customer_rank', '=', 0),
        ], limit=1)
        
        if not partner:
            # Create partner without external ID to avoid "spaces in external ID" error
            # External IDs are auto-generated by Odoo and should not contain spaces
            # Use sudo() to avoid any automatic xml_id generation issues
            partner = Partner.sudo().create({
                'name': partner_name,
                'is_company': True,
                'company_id': warehouse.company_id.id if warehouse.company_id else False,
                'comment': _("Partenaire interne pour les transferts inter-entrepôts"),
            })
        
        return partner

    @api.model
    def _cron_auto_confirm_draft_transfers(self, limit=50):
        """Cron: auto-confirm draft transfers at a configured time of day per warehouse.

        Optimized to prevent timeout:
        - Smaller batch size (50 instead of 1000)
        - Process one batch per warehouse per run
        - Better error handling
        - Processes warehouses one at a time to ensure quick completion

        For each warehouse with iwt_auto_confirm_delay_hours set, at the configured
        local time HH:MM (user/server timezone) we confirm draft transfers for
        that warehouse. Multiple cron runs will process all transfers over time.
        """
        # OPTIMIZATION: Compute datetime once outside the loop
        now_utc = fields.Datetime.now()
        now_local = fields.Datetime.context_timestamp(self, now_utc)
        Warehouse = self.env['stock.warehouse'].sudo()
        # Only warehouses with a positive configured time (00:00 means disabled)
        warehouses = Warehouse.search([('iwt_auto_confirm_delay_hours', '>', 0.0)])
        if not warehouses:
            return

        Transfer = self.sudo()  # run under sudo to avoid user-specific restrictions
        for wh in warehouses:
            delay = wh.iwt_auto_confirm_delay_hours
            if delay <= 0:
                continue

            # Interpret delay as a time of day (float hours) in local timezone.
            hours = int(delay)
            minutes = int(round((delay - hours) * 60))
            if hours < 0 or hours > 23 or minutes < 0 or minutes > 59:
                continue  # invalid time, ignore

            # Build today's target time in the same (local) timezone as now_local
            target_today = now_local.replace(hour=hours, minute=minutes, second=0, microsecond=0)

            # Only run for this warehouse once the configured time is reached today
            if now_local < target_today:
                continue

            # Once the time is reached for the day, confirm draft transfers for this warehouse
            domain = [
                ('warehouse_id', '=', wh.id),
                ('state', '=', 'draft'),
            ]
            
            # OPTIMIZATION: Process only 1 batch per warehouse per run (50 transfers max)
            # This ensures the cron completes quickly. Multiple runs will process all transfers.
            drafts = Transfer.search(domain, limit=limit, order='date asc')
            if drafts:
                try:
                    drafts.action_confirm()
                except Exception as e:
                    _logger.error(
                        "Error confirming transfers for warehouse %s (id=%s): %s",
                        wh.name, wh.id, str(e)
                    )
                    # Continue with next warehouse instead of breaking entire cron
                    continue

    @api.constrains('route_id', 'state')
    def _check_single_draft_per_route(self):
        """Forbid more than one draft transfer per route at the same time.

        Business rule:
        - If there is already a draft IWT for a route, you cannot create another
          draft for the same route until the first one leaves 'draft' (confirmed/cancelled).
        """
        # Work only on draft records with a route
        drafts = self.filtered(lambda t: t.state == 'draft' and t.route_id)
        if not drafts:
            return

        # OPTIMIZATION: Batch check - get all existing drafts per route in one query
        route_ids = list(set(drafts.mapped('route_id').ids))
        if not route_ids:
            return

        existing_draft_ids = set(self.ids)
        # Single search for all existing drafts with these routes
        existing_drafts = self.search([
            ('route_id', 'in', route_ids),
            ('state', '=', 'draft'),
        ])
        
        # Group by route_id
        drafts_by_route = {}
        for draft in existing_drafts:
            if draft.id not in existing_draft_ids:  # Exclude current records
                route_id = draft.route_id.id
                if route_id not in drafts_by_route:
                    drafts_by_route[route_id] = []
                drafts_by_route[route_id].append(draft.id)

        # Check each draft against existing ones
        for transfer in drafts:
            route_id = transfer.route_id.id
            if route_id in drafts_by_route:
                raise ValidationError(
                    _("Un brouillon de transfert existe déjà pour la route '%s'. "
                      "Veuillez confirmer ou annuler le transfert existant avant d'en créer un nouveau.")
                    % transfer.route_id.display_name
                )

    def _create_replenishment_pickings(self):
        """Create delivery + receipt pickings for the transfer using Odoo's procurement system.
        
        This method uses procurement.group.run() (like product.replenish) to automatically
        follow warehouse expedition/reception steps (1, 2, or 3 steps) as configured in
        each warehouse's settings.
        
        Flow:
        1) Delivery: Use procurement to create moves from supplier warehouse stock to transit,
           following the supplier warehouse's expedition steps (Stock → Pack → Output → Transit)
        2) Receipt: Use procurement to create moves from transit to receiver warehouse stock,
           following the receiver warehouse's reception steps (Transit → Input → Quality → Stock)
        """
        self.ensure_one()
        
        if not self.warehouse_id or not self.warehouse_id.lot_stock_id:
            raise ValidationError(_("L'emplacement de stock n'est pas configuré pour l'entrepôt source."))
        if not self.dest_warehouse_id:
            raise ValidationError(_("L'entrepôt de réapprovisionnement n'a pas été déterminé depuis la route."))
        
        # Resolve picking types from the selected route:
        # Support multi-step flows: find rules that connect warehouses through transit
        # For outgoing: find rule that goes to transit, then trace back to find initial source (Stock)
        # This supports all expedition methods:
        # - 1 step: Stock → Transit
        # - 2 steps: Stock → Output → Transit
        # - 3 steps: Stock → Pack → Output → Transit
        
        Location = self.env['stock.location']
        dest_view_loc = getattr(self.dest_warehouse_id, 'view_location_id', False) or self.dest_warehouse_id.lot_stock_id
        
        # Step 1: Find the rule that goes TO transit (last rule in the chain)
        transit_rule = self.route_id.rule_ids.filtered(
            lambda r: r.action == "pull"
            and r.picking_type_id
            and r.picking_type_id.warehouse_id == self.dest_warehouse_id
            and r.location_src_id
            and r.location_dest_id
            # Source must be from the supplier warehouse (stock, input, output, pack, etc.)
            and (r.location_src_id.id == self.dest_warehouse_id.lot_stock_id.id
                 or (dest_view_loc and Location.search_count([
                     ('id', '=', r.location_src_id.id),
                     ('id', 'child_of', dest_view_loc.id)
                 ]) > 0))
            # Destination must be transit
            and r.location_dest_id.usage == 'transit'
        )[:1]
        
        if not transit_rule:
            raise ValidationError(
                _("La route doit contenir une règle depuis l'entrepôt fournisseur vers un emplacement TRANSIT.")
            )
        
        # Step 2: Trace back the chain to find the initial source location (Stock)
        # For multi-step flows, we need to find where the chain starts
        # Example chains:
        # - 1 step: Stock → Transit (transit_rule.location_src_id = Stock)
        # - 2 steps: Stock → Output → Transit (need to find Stock → Output rule)
        # - 3 steps: Stock → Pack → Output → Transit (need to find Stock → Pack and Pack → Output rules)
        
        delivery_src = transit_rule.location_src_id
        delivery_dst = transit_rule.location_dest_id  # Transit location
        
        # Check if this is already the stock location (1-step flow)
        if delivery_src.id == self.dest_warehouse_id.lot_stock_id.id:
            # Direct from stock - 1 step flow
            outgoing_rule = transit_rule
            # delivery_src is already Stock, delivery_dst is Transit
        else:
            # Multi-step flow - trace back to find stock location
            # Build a map of rules: destination -> source for this warehouse
            rule_map = {}  # {dest_location_id: (rule, src_location_id)}
            for rule in self.route_id.rule_ids:
                if (rule.action == "pull"
                    and rule.picking_type_id
                    and rule.picking_type_id.warehouse_id == self.dest_warehouse_id
                    and rule.location_src_id
                    and rule.location_dest_id
                    and dest_view_loc
                    and Location.search_count([
                        ('id', '=', rule.location_src_id.id),
                        ('id', 'child_of', dest_view_loc.id)
                    ]) > 0):
                    rule_map[rule.location_dest_id.id] = (rule, rule.location_src_id.id)
            
            # Trace back from transit_rule.location_src_id to find stock
            current_loc = delivery_src
            chain = [transit_rule]
            max_iterations = 10  # Safety limit
            iteration = 0
            
            while (current_loc.id != self.dest_warehouse_id.lot_stock_id.id 
                   and iteration < max_iterations):
                iteration += 1
                # Find rule that has current_loc as destination
                if current_loc.id in rule_map:
                    prev_rule, prev_src = rule_map[current_loc.id]
                    chain.insert(0, prev_rule)  # Add to beginning of chain
                    current_loc = self.env['stock.location'].browse(prev_src)
                else:
                    # No previous rule found - use current location as source
                    break
            
            # Use the first rule in the chain (closest to stock) or transit_rule if no chain found
            outgoing_rule = chain[0] if chain else transit_rule
        
        # Always use Stock as the initial source for delivery
        # Odoo's procurement engine will automatically create intermediate pickings
        # (Stock → Pack → Output → Transit) when we create a move from Stock to Transit
        delivery_src = self.dest_warehouse_id.lot_stock_id
        
        # For incoming: find rule from transit that goes to destination warehouse
        # This can be incoming, internal, or any rule that ends in destination warehouse stock/input/output
        incoming_rule = self.route_id.rule_ids.filtered(
            lambda r: r.action == "pull"
            and r.picking_type_id
            and r.picking_type_id.warehouse_id == self.warehouse_id
            and r.location_src_id
            and r.location_dest_id
            # Source must be transit (matching delivery_dst)
            and r.location_src_id.id == delivery_dst.id
            # Destination must be in the receiver warehouse (stock, input, output, pack, etc.)
            and (r.location_dest_id.id == self.warehouse_id.lot_stock_id.id
                 or (hasattr(self.warehouse_id, 'view_location_id') 
                     and self.warehouse_id.view_location_id
                     and Location.search_count([
                         ('id', '=', r.location_dest_id.id),
                         ('id', 'child_of', self.warehouse_id.view_location_id.id)
                     ]) > 0))
        )[:1]

        if not incoming_rule:
            raise ValidationError(
                _("La route sélectionnée doit contenir une règle qui connecte le transit à l'entrepôt destinataire.\n"
                  "Les règles peuvent être de type outgoing, incoming, ou internal pour supporter les flux multi-étapes.")
            )

        # For multi-step flows, use the picking type from the rule that goes to Transit
        # This ensures Odoo's procurement engine creates intermediate pickings automatically
        # when we create a move from Stock to Transit
        # Use transit_rule's picking type (the rule that goes to Transit)
        outgoing_picking_type = transit_rule.picking_type_id
        incoming_picking_type = incoming_rule.picking_type_id

        # Locations: delivery goes from initial source (Stock) to Transit
        # Odoo will automatically create intermediate pickings (Stock → Pack → Output → Transit) via procurement
        # delivery_src is already set to the initial source (Stock) from the chain tracing above
        # delivery_dst is already set to Transit from transit_rule above
        receipt_src = incoming_rule.location_src_id
        receipt_dst = incoming_rule.location_dest_id

        # Safety: avoid double stock increase on destination warehouse.
        # Correct 2-step inter-warehouse flow is:
        #   supplier_stock -> TRANSIT (delivery picking)
        #   TRANSIT -> receiver_stock (receipt picking)
        #
        # If delivery_dst is already the receiver stock (or any internal location of the receiver),
        # validating delivery will increase receiver quantities, and validating receipt will increase again.
        # We therefore enforce that the intermediate location is a TRANSIT location and that
        # the chain is consistent (receipt_src == delivery_dst).
        if receipt_src.id != delivery_dst.id:
            raise ValidationError(
                _(
                    "La route sélectionnée est incohérente. "
                    "Pour éviter un double impact de stock, la destination de la règle d'envoi "
                    "doit être identique à la source de la règle de réception (TRANSIT)."
                )
            )
        if delivery_dst.usage != 'transit':
            raise ValidationError(
                _(
                    "La route sélectionnée doit utiliser un emplacement TRANSIT comme étape intermédiaire.\n"
                    "- Envoi: stock fournisseur → TRANSIT\n"
                    "- Réception: TRANSIT → stock de l'entrepôt source\n"
                    "Sinon, valider l'envoi puis la réception ajoutera la quantité deux fois dans l'entrepôt."
                )
            )

        # Make sure the TRANSIT location is NOT inside any warehouse view location tree.
        # Otherwise, Odoo stock by-warehouse may count transit quants as part of that warehouse,
        # and you'll see the quantity "added" before reception.
        receiver_root = getattr(self.warehouse_id, 'view_location_id', False) or self.warehouse_id.lot_stock_id
        sender_root = getattr(self.dest_warehouse_id, 'view_location_id', False) or self.dest_warehouse_id.lot_stock_id
        Location = self.env['stock.location']
        if receiver_root and Location.search_count([('id', '=', delivery_dst.id), ('id', 'child_of', receiver_root.id)]) > 0:
            raise ValidationError(
                _(
                    "L'emplacement TRANSIT (%s) est configuré *dans* l'arborescence de l'entrepôt source.\n"
                    "Déplacez-le sous un emplacement 'Virtual Locations' (hors entrepôts), sinon le stock sera compté "
                    "dans l'entrepôt avant validation de la réception."
                ) % delivery_dst.display_name
            )
        if sender_root and Location.search_count([('id', '=', delivery_dst.id), ('id', 'child_of', sender_root.id)]) > 0:
            raise ValidationError(
                _(
                    "L'emplacement TRANSIT (%s) est configuré *dans* l'arborescence de l'entrepôt fournisseur.\n"
                    "Déplacez-le sous un emplacement 'Virtual Locations' (hors entrepôts) pour un suivi correct."
                ) % delivery_dst.display_name
            )

        # Validate that receipt destination is associated with the warehouse
        # This supports multi-step flows: Input -> Quality -> Stock (3 steps)
        # or Input -> Stock (2 steps) or direct to Stock (1 step)
        # The destination can be:
        # - Physical locations under view_location_id (Stock, Input, Quality, etc.)
        # - Virtual/control locations used by the warehouse (e.g., for counting/reception)
        # - Any location associated with the warehouse via picking_type_id
        receiver_root = getattr(self.warehouse_id, 'view_location_id', False) or self.warehouse_id.lot_stock_id
        if not receiver_root:
            raise ValidationError(
                _("L'emplacement racine de l'entrepôt source n'est pas configuré.")
            )
        
        # Check if receipt destination is:
        # 1. Under warehouse view location (physical locations: Stock, Input, Quality, etc.)
        # 2. OR associated with the warehouse via the picking type (virtual/control locations for counting)
        is_under_warehouse = Location.search_count([
            ('id', '=', receipt_dst.id), 
            ('id', 'child_of', receiver_root.id)
        ]) > 0
        
        # Also allow if the picking type is associated with the warehouse
        # (for virtual/control locations used by receptionists for counting)
        is_warehouse_picking_type = (
            incoming_rule.picking_type_id 
            and incoming_rule.picking_type_id.warehouse_id 
            and incoming_rule.picking_type_id.warehouse_id.id == self.warehouse_id.id
        )
        
        if not is_under_warehouse and not is_warehouse_picking_type:
            raise ValidationError(
                _(
                    "La règle de réception doit être associée à l'entrepôt source.\n"
                    "La destination peut être :\n"
                    "- Un emplacement physique sous %s (Stock, Input, Quality, etc.)\n"
                    "- Un emplacement virtuel/de contrôle utilisé par l'entrepôt (pour comptage/réception)\n"
                    "Vérifiez que le type d'opération de la règle de réception est bien associé à l'entrepôt source."
                ) % receiver_root.display_name
            )

        # Build descriptive origin for delivery: "Réassort - [Entrepôt source] (IWTxxxxx)"
        delivery_origin = _("Réassort - %s (%s)") % (self.warehouse_id.name, self.name)

        # Use procurement system (like product.replenish) to create moves automatically
        # This will follow all warehouse expedition/reception steps (1, 2, or 3 steps)
        # as configured in each warehouse's settings
        Procurement = self.env['procurement.group'].Procurement
        
        # Create separate procurement groups for delivery and receipt to avoid move duplication
        delivery_group = self.env["procurement.group"].create(
            {
                "name": _("Livraison - %s") % self.name,
                "partner_id": self._get_or_create_warehouse_partner(self.warehouse_id).id,
            }
        )
        receipt_group = self.env["procurement.group"].create(
            {
                "name": _("Réception - %s") % self.name,
                "partner_id": self._get_or_create_warehouse_partner(self.warehouse_id).id,
            }
        )
        
        # First, create delivery procurements (from supplier warehouse to transit)
        delivery_procurements = []
        for line in self.transfer_line_ids:
            if not line.product_id or line.quantity <= 0:
                continue
            
            # Delivery procurement: from supplier warehouse stock to transit
            # Odoo will automatically create intermediate moves according to warehouse expedition steps
            # (1 step: Stock → Transit, 2 steps: Stock → Output → Transit, 3 steps: Stock → Pack → Output → Transit)
            delivery_procurements.append(
                Procurement(
                line.product_id,
                line.quantity,
                line.product_id.uom_id,
                    delivery_dst,  # Destination: transit location
                    _("Réassort: %s") % self.warehouse_id.name,
                    delivery_origin,
                self.company_id,
                    {
                        'warehouse_id': self.dest_warehouse_id,
                'route_ids': self.route_id,
                        'date_planned': fields.Datetime.now(),
                        'group_id': delivery_group,
                        'partner_id': self._get_or_create_warehouse_partner(self.warehouse_id).id,
                    }
                )
            )
        
        # Run delivery procurements first
        try:
            self.env['procurement.group'].with_context(clean_context(self.env.context)).run(
                delivery_procurements, raise_user_error=True
            )
        except UserError as error:
            raise ValidationError(
                _("Erreur lors de la création des mouvements de livraison : %s") % str(error)
            )
        
        # Then, create receipt moves MANUALLY (from transit to receiver warehouse stock)
        # CRITICAL: We create moves manually instead of using procurement to prevent
        # the creation of pickings in the wrong warehouse (supplier warehouse).
        # We only use rules from the receiver warehouse to ensure pickings are created in the correct warehouse.
        
        # Filter rules to only use those from the receiver warehouse
        receiver_warehouse_rules = self.route_id.rule_ids.filtered(
            lambda r: r.picking_type_id 
            and r.picking_type_id.warehouse_id == self.warehouse_id  # Only rules in receiver warehouse
        )
        
        # Also include internal rules that are part of the reception chain
        # (e.g., Input -> Quality -> Stock for 3-step flows)
        receiver_view_location = getattr(self.warehouse_id, 'view_location_id', False) or self.warehouse_id.lot_stock_id
        if receiver_view_location:
            internal_rules = self.route_id.rule_ids.filtered(
                lambda r: r.action == 'pull'
                and r.location_dest_id
                and Location.search_count([
                    ('id', '=', r.location_dest_id.id),
                    ('id', 'child_of', receiver_view_location.id)
                ]) > 0
                and r.picking_type_id
                and r.picking_type_id.warehouse_id == self.warehouse_id
            )
            receiver_warehouse_rules |= internal_rules
        
        if not receiver_warehouse_rules:
            raise ValidationError(
                _("La route '%s' ne contient pas de règles associées à l'entrepôt récepteur '%s'. "
                  "Vérifiez la configuration de la route.")
                % (self.route_id.name, self.warehouse_id.name)
            )
        
        # Build the chain of rules from transit to final stock
        # Start from transit location (receipt_src) and follow rules to final stock (warehouse_id.lot_stock_id)
        receipt_rule_chain = []
        current_location = receipt_src
        final_location = self.warehouse_id.lot_stock_id
        
        # Find the chain of rules from transit to final stock
        visited_locations = set()
        while current_location and current_location.id != final_location.id:
            if current_location.id in visited_locations:
                # Prevent infinite loops
                break
            visited_locations.add(current_location.id)
            
            # Find the next rule that pulls from current_location
            next_rule = receiver_warehouse_rules.filtered(
                lambda r: r.location_src_id and r.location_src_id.id == current_location.id
            )
            
            if not next_rule:
                # No more rules in chain - we've reached the end or there's a gap
                break
            
            # Take the first matching rule (should be unique for a given source location)
            rule = next_rule[0]
            receipt_rule_chain.append(rule)
            current_location = rule.location_dest_id
        
        if not receipt_rule_chain:
            raise ValidationError(
                _("Impossible de trouver une chaîne de règles de réception de %s vers %s pour l'entrepôt %s.")
                % (receipt_src.display_name, final_location.display_name, self.warehouse_id.name)
            )
        
        # Create moves manually following the rule chain
        # This ensures pickings are created in the receiver warehouse only
        receipt_moves = self.env['stock.move']
        partner = self._get_or_create_warehouse_partner(self.warehouse_id)
        
        for line in self.transfer_line_ids:
            if not line.product_id or line.quantity <= 0:
                continue
            
            # Create moves following the rule chain
            previous_move = None
            for rule in receipt_rule_chain:
                move_vals = {
                    'name': _("Réception: %s") % self.name,
                    'product_id': line.product_id.id,
                    'product_uom': line.product_id.uom_id.id,
                    'product_uom_qty': line.quantity,
                    'location_id': rule.location_src_id.id,
                    'location_dest_id': rule.location_dest_id.id,
                    'picking_type_id': rule.picking_type_id.id,
                    'origin': self.name,
                    'group_id': receipt_group.id,
                    'partner_id': partner.id,
                    'company_id': self.company_id.id if self.company_id else False,
                    'date': fields.Datetime.now(),
                }
                
                move = self.env['stock.move'].create(move_vals)
                receipt_moves |= move
                
                # Link moves in chain (if multi-step)
                if previous_move:
                    move.move_orig_ids = [(4, previous_move.id)]
                
                previous_move = move
        
        # Confirm moves to create pickings automatically in the correct warehouse
        if receipt_moves:
            receipt_moves._action_confirm()
            # Unreserve receipt pickings to keep them in waiting state until delivery is validated
            receipt_pickings = receipt_moves.mapped('picking_id')

            for picking in receipt_pickings:
                if picking.state == 'assigned':
                    # Unreserve moves to put picking back to waiting state
                    picking.move_ids.mapped('move_line_ids').unlink()
                    picking._compute_state()
        
        # Find the created pickings from procurement groups
        # Delivery picking: should be the one going from supplier warehouse to transit
        delivery_pickings = delivery_group.stock_move_ids.mapped('picking_id')
        
        # Filter for the final delivery picking (going TO transit)
        # In multi-step flows, there may be intermediate pickings (Stock -> Pack -> Output -> Transit)
        # We want only the final one that goes TO transit
        delivery_picking_candidates = delivery_pickings.filtered(
            lambda p: p.location_dest_id.id == delivery_dst.id
            and p.picking_type_id.warehouse_id == self.dest_warehouse_id
        )
        
        # Check for duplicates - if multiple pickings match, log warning and take first
        if len(delivery_picking_candidates) > 1:
            _logger.warning(
                "Multiple delivery pickings found for transfer %s: %s. Using first one: %s",
                self.name,
                [p.name for p in delivery_picking_candidates],
                delivery_picking_candidates[0].name
            )
        delivery_picking = delivery_picking_candidates[:1]
        
        # Receipt picking: should be the one going from transit to receiver warehouse
        # Get pickings from manually created moves (all moves are in receiver warehouse, no wrong pickings)
        receipt_pickings = receipt_moves.mapped('picking_id').filtered(
            lambda p: p.state != 'cancel'  # Exclude cancelled pickings
        )
        
        # Filter for the first receipt picking (coming FROM transit)
        # CRITICAL: Must be in the RECEIVER warehouse (self.warehouse_id), NOT the supplier warehouse (self.dest_warehouse_id)
        # In multi-step flows, there may be intermediate pickings (Transit -> Entree -> Quality -> Stock)
        # We want the first one that comes FROM transit and is in the receiver warehouse
        receipt_picking_candidates = receipt_pickings.filtered(
            lambda p: p.location_id.id == receipt_src.id
            and p.picking_type_id.warehouse_id == self.warehouse_id  # Must be receiver warehouse
            and p.picking_type_id.warehouse_id.id != self.dest_warehouse_id.id  # NOT supplier warehouse
        )
        
        # If still multiple candidates, prefer the one with the correct picking type (Receipts, not Delivery Orders)
        if len(receipt_picking_candidates) > 1:
            # Prefer picking type that is for receipts (in_type_id) over outgoing (out_type_id)
            preferred_picking = receipt_picking_candidates.filtered(
                lambda p: p.picking_type_id == self.warehouse_id.in_type_id
            )[:1]
            if preferred_picking:
                receipt_picking = preferred_picking
            else:
                receipt_picking = receipt_picking_candidates[:1]
            
            _logger.warning(
                "Multiple receipt pickings found for transfer %s: %s. Using: %s (warehouse: %s, type: %s)",
                self.name,
                [(p.name, p.picking_type_id.warehouse_id.name, p.picking_type_id.name) 
                 for p in receipt_picking_candidates],
                receipt_picking.name if receipt_picking else 'None',
                receipt_picking.picking_type_id.warehouse_id.name if receipt_picking else 'None',
                receipt_picking.picking_type_id.name if receipt_picking else 'None'
            )
        else:
            receipt_picking = receipt_picking_candidates[:1]
        
        # Verify no duplication in moves (same product, same locations).
        if delivery_picking:
            delivery_moves = delivery_picking.move_ids.filtered(
                lambda m: m.location_dest_id.id == delivery_dst.id
            )
            # Group moves by product to check for duplicates
            moves_by_product = {}
            for move in delivery_moves:
                product_id = move.product_id.id
                if product_id in moves_by_product:
                    _logger.warning(
                        "Duplicate move detected for product %s in delivery picking %s (transfer %s). "
                        "Moves: %s and %s. Quantities: %s and %s",
                        move.product_id.display_name,
                        delivery_picking.name,
                        self.name,
                        moves_by_product[product_id].id,
                        move.id,
                        moves_by_product[product_id].product_uom_qty,
                        move.product_uom_qty
                    )
                else:
                    moves_by_product[product_id] = move
        
        if receipt_picking:
            receipt_moves = receipt_picking.move_ids.filtered(
                lambda m: m.location_id.id == receipt_src.id
            )
            # Group moves by product to check for duplicates
            moves_by_product = {}
            for move in receipt_moves:
                product_id = move.product_id.id
                if product_id in moves_by_product:
                    _logger.warning(
                        "Duplicate move detected for product %s in receipt picking %s (transfer %s). "
                        "Moves: %s and %s. Quantities: %s and %s",
                        move.product_id.display_name,
                        receipt_picking.name,
                        self.name,
                        moves_by_product[product_id].id,
                        move.id,
                        moves_by_product[product_id].product_uom_qty,
                        move.product_uom_qty
                    )
                else:
                    moves_by_product[product_id] = move
        
        if not delivery_picking:
            # Log all created pickings for debugging
            _logger.error(
                "Delivery picking not found for transfer %s. Created pickings: %s",
                self.name,
                [(p.name, p.location_id.name, p.location_dest_id.name, p.picking_type_id.name) 
                 for p in delivery_pickings]
            )
            raise ValidationError(
                _("Impossible de trouver le bon de livraison créé par le système de procurement.")
            )
        if not receipt_picking:
            # Log all created pickings for debugging
            _logger.error(
                "Receipt picking not found for transfer %s (receiver: %s, supplier: %s). "
                "Created pickings: %s",
                self.name,
                self.warehouse_id.name,
                self.dest_warehouse_id.name if self.dest_warehouse_id else 'None',
                [(p.name, p.location_id.name, p.location_dest_id.name, 
                  p.picking_type_id.name, p.picking_type_id.warehouse_id.name) 
                 for p in receipt_pickings]
            )
            raise ValidationError(
                _("Impossible de trouver le bon de réception créé par le système de procurement. "
                  "Vérifiez que la route est correctement configurée pour l'entrepôt de réception %s.")
                % self.warehouse_id.name
            )
        
        # Set user on pickings
        if self.user_id:
            delivery_picking.user_id = self.user_id.id
            receipt_picking.user_id = self.user_id.id
        
        # Link delivery move to transfer lines (for traceability)
        # IMPORTANT: Get the FINAL move (the one going TO transit), not intermediate moves
            for line in self.transfer_line_ids:
                if not line.product_id:
                    continue
            # Find the move that goes TO transit (final delivery move)
            move = delivery_picking.move_ids.filtered(
                lambda m: m.product_id == line.product_id 
                and m.location_dest_id.id == delivery_dst.id
            )
            if move:
                line.move_id = move[0].id
    
        # Ensure the reception picking stays in a waiting state until
        # the delivery picking is validated. We explicitly unreserve it
        # if Odoo auto-reserved it at confirmation time.
        if receipt_picking.state == 'assigned':
            moves = receipt_picking.move_ids
            # In Odoo 16 the proper way to release reservations is on moves
            # via `_do_unreserve()`. We also recompute the picking state so
            # it goes back to a non-ready state (waiting/confirmed).
            if hasattr(moves, "_do_unreserve"):
                moves._do_unreserve()
            else:
                # Very defensive fallback for non-standard deployments:
                # remove move lines to free reservations.
                moves.mapped("move_line_ids").unlink()
            # Recompute picking state after unreservation
            if hasattr(receipt_picking, "_compute_state"):
                receipt_picking._compute_state()
        
        return {
            'delivery_picking': delivery_picking,
            'receipt_picking': receipt_picking,
        }

    def action_view_picking(self):
        """Smart button: open the delivery stock picking."""
        self.ensure_one()
        if not self.picking_id:
            return False
        return {
            'type': 'ir.actions.act_window',
            'name': _("Bon de livraison"),
            'res_model': 'stock.picking',
            'view_mode': 'form',
            'res_id': self.picking_id.id,
        }

    def action_view_receipt_picking(self):
        """Smart button: open the reception stock picking."""
        self.ensure_one()
        if not self.receipt_picking_id:
            return False
        return {
            'type': 'ir.actions.act_window',
            'name': _("Bon de réception"),
            'res_model': 'stock.picking',
            'view_mode': 'form',
            'res_id': self.receipt_picking_id.id,
        }
