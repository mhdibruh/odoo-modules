# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import timedelta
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
        tracking=True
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
    picking_state = fields.Selection(related='picking_id.state', string='État du bon de livraison', readonly=True)
    receipt_picking_state = fields.Selection(related='receipt_picking_id.state', string='État du bon de réception', readonly=True)
    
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
        """
        for transfer in self:
            transfer._picking_state_trigger = False  # Dummy value
            
            # Only auto-update if in 'confirmed' or 'in_transit' state
            if transfer.state not in ('confirmed', 'in_transit'):
                continue
            
            delivery_done = transfer.picking_id and transfer.picking_id.state == 'done'
            receipt_done = transfer.receipt_picking_id and transfer.receipt_picking_id.state == 'done'
            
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

        Only include routes that have at least one PULL rule whose destination
        location is under the selected warehouse's view location (preferred),
        falling back to stock location.
        """
        Rule = self.env['stock.rule']
        for transfer in self:
            if not transfer.warehouse_id:
                transfer.allowed_route_ids = [(6, 0, [])]
                continue

            # Determine destination root: prefer view_location_id (covers Stock/Input/Output/etc),
            # fallback to lot_stock_id if view_location_id is not available.
            dest_root_loc = getattr(transfer.warehouse_id, 'view_location_id', False) or transfer.warehouse_id.lot_stock_id
            if not dest_root_loc:
                transfer.allowed_route_ids = [(6, 0, [])]
                continue

            # Compute allowed routes directly from stock.rules for performance:
            # - must be pull rules
            # - destination under the warehouse root location
            # - route must belong to the same company or be global
            rule_domain = [
                ('action', '=', 'pull'),
                ('location_dest_id', 'child_of', dest_root_loc.id),
            ]
            if transfer.warehouse_id.company_id:
                rule_domain += ['|', ('route_id.company_id', '=', False), ('route_id.company_id', '=', transfer.warehouse_id.company_id.id)]
            else:
                rule_domain += [('route_id.company_id', '=', False)]

            grouped = Rule.read_group(rule_domain, ['route_id'], ['route_id'])
            allowed_route_ids = [g['route_id'][0] for g in grouped if g.get('route_id')]
            transfer.allowed_route_ids = [(6, 0, allowed_route_ids)]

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
            receiver_stock_location = receiver_warehouse.lot_stock_id
            if not receiver_stock_location:
                transfer.dest_warehouse_id = False
                continue
            
            Location = self.env['stock.location']
            Warehouse = self.env['stock.warehouse']
            
            # Get all warehouses in same company (excluding receiver warehouse)
            all_warehouses = Warehouse.search([
                ('lot_stock_id', '!=', False),
                ('id', '!=', receiver_warehouse.id),
                ('company_id', 'in', [False, receiver_warehouse.company_id.id])
            ])
            
            # Build set of receiver warehouse locations (stock + all children)
            receiver_location_ids = set([receiver_stock_location.id])
            receiver_child_locations = Location.search([('id', 'child_of', receiver_stock_location.id)])
            receiver_location_ids.update(receiver_child_locations.ids)
            
            # Helper: Find warehouse that owns a location
            def find_warehouse_for_location(loc):
                """Find which warehouse owns this location by checking lot_stock_id"""
                if not loc:
                    return False
                for wh in all_warehouses:
                    if not wh.lot_stock_id:
                        continue
                    # Direct match
                    if loc.id == wh.lot_stock_id.id:
                        return wh
                    # Check if location is child of warehouse stock
                    # Use parent_path for performance (Odoo's standard method)
                    if hasattr(loc, 'parent_path') and hasattr(wh.lot_stock_id, 'parent_path'):
                        if loc.parent_path and wh.lot_stock_id.parent_path:
                            # parent_path format: "1/2/3/" - check if loc is descendant
                            if loc.parent_path.startswith(wh.lot_stock_id.parent_path):
                                return wh
                return False
            
            # Method 1: Find rules that deliver TO receiver warehouse, then get source warehouse
            # This is the most reliable method for standard Odoo replenishment routes
            supplier_warehouse = False
            
            for rule in transfer.route_id.rule_ids:
                # Rule must have both source and destination locations
                if not rule.location_src_id or not rule.location_dest_id:
                    continue
                
                # Check if rule delivers TO receiver warehouse (direct or transit)
                dest_loc = rule.location_dest_id
                if dest_loc.id in receiver_location_ids:
                    # This rule delivers to receiver warehouse
                    # Find which warehouse owns the source location
                    supplier_warehouse = find_warehouse_for_location(rule.location_src_id)
                    if supplier_warehouse:
                        break
                
                # Also check transit locations: if dest is transit, follow chain
                if dest_loc.usage == 'transit':
                    # Transit location - check if there's a follow-up rule that delivers to receiver
                    follow_up_rules = transfer.route_id.rule_ids.filtered(
                        lambda r: r.location_src_id and r.location_src_id.id == dest_loc.id
                    )
                    for follow_rule in follow_up_rules:
                        if follow_rule.location_dest_id and follow_rule.location_dest_id.id in receiver_location_ids:
                            # Found chain: source -> transit -> receiver
                            supplier_warehouse = find_warehouse_for_location(rule.location_src_id)
                            if supplier_warehouse:
                                break
                    if supplier_warehouse:
                        break
            
            # Method 2: Fallback - check picking_type warehouse (for routes with explicit warehouse assignment)
            if not supplier_warehouse:
                for rule in transfer.route_id.rule_ids:
                    # Check propagate_warehouse_id (explicit inter-warehouse field)
                    if hasattr(rule, 'propagate_warehouse_id') and rule.propagate_warehouse_id:
                        if rule.propagate_warehouse_id.id != receiver_warehouse.id:
                            supplier_warehouse = rule.propagate_warehouse_id
                            break
                    # Check picking_type warehouse (may indicate source)
                    if rule.picking_type_id and rule.picking_type_id.warehouse_id:
                        pt_wh = rule.picking_type_id.warehouse_id
                        if pt_wh.id != receiver_warehouse.id:
                            supplier_warehouse = pt_wh
                            break
            
            # Method 3: Fallback - trace location_src_id directly for any rule
            if not supplier_warehouse:
                for rule in transfer.route_id.rule_ids:
                    if rule.location_src_id:
                        supplier_warehouse = find_warehouse_for_location(rule.location_src_id)
                        if supplier_warehouse:
                            break
            
            transfer.dest_warehouse_id = supplier_warehouse

    @api.onchange('route_id')
    def _onchange_route_id(self):
        """Clear destination warehouse and recompute when route changes"""
        if self.route_id and self.warehouse_id:
            # Force recomputation
            self._compute_dest_warehouse_from_route()
            # Force recomputation of products - CRITICAL: only products from dest_warehouse_id
            self._compute_allowed_product_ids()
            # Clear existing lines if dest_warehouse changed
            if self.transfer_line_ids:
                for line in self.transfer_line_ids:
                    if line.product_id and line.product_id.id not in self.allowed_product_ids.ids:
                        line.product_id = False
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
            wh = transfer.dest_warehouse_id
            if not wh or not wh.lot_stock_id:
                continue
            transfers_by_location.setdefault(wh.lot_stock_id.id, []).append(transfer)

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
        - The route must have at least one delivery (outgoing) rule from dest_warehouse_id
        - The route must have at least one receipt (incoming) rule to warehouse_id

        We no longer force the route to have *exactly* 2 rules, to avoid
        conflicts with existing configurations or additional internal steps.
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
            
            route_rules = transfer.route_id.rule_ids
            
            # Check that we have at least one outgoing rule from dest_warehouse_id
            outgoing_rule = False
            # And at least one incoming rule to warehouse_id
            incoming_rule = False
            
            for rule in route_rules:
                picking_type = rule.picking_type_id
                if not picking_type:
                    continue
                
                # Delivery (outgoing) from dest_warehouse_id
                if (
                    picking_type.code == 'outgoing'
                    and picking_type.warehouse_id == transfer.dest_warehouse_id
                ):
                    outgoing_rule = True
                
                # Receipt (incoming) to warehouse_id
                elif (
                    picking_type.code == 'incoming'
                    and picking_type.warehouse_id == transfer.warehouse_id
                ):
                    incoming_rule = True
            
            if not outgoing_rule:
                raise ValidationError(
                    _('La route "%s" doit avoir au moins une règle de livraison (outgoing) depuis l\'entrepôt de réapprovisionnement "%s".')
                    % (transfer.route_id.name, transfer.dest_warehouse_id.name)
                )
            
            if not incoming_rule:
                raise ValidationError(
                    _('La route "%s" doit avoir au moins une règle de réception (incoming) vers l\'entrepôt source "%s".')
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
        
        This creates both delivery (outgoing) and receipt (incoming) pickings
        based on the selected route. The route must have exactly 2 rules:
        - 1 delivery rule (outgoing) from dest_warehouse_id
        - 1 receipt rule (incoming) to warehouse_id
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
            route_rules = transfer.route_id.rule_ids
            # Check that we have at least one outgoing rule from dest_warehouse_id
            outgoing_rule = False
            incoming_rule = False
            
            for rule in route_rules:
                picking_type = rule.picking_type_id
                if not picking_type:
                    continue
                
                if (picking_type.code == 'outgoing' and 
                    picking_type.warehouse_id == transfer.dest_warehouse_id):
                    outgoing_rule = True
                elif (picking_type.code == 'incoming' and 
                      picking_type.warehouse_id == transfer.warehouse_id):
                    incoming_rule = True
            
            if not outgoing_rule:
                raise ValidationError(
                    _('La route "%s" doit avoir au moins une règle de livraison (outgoing) depuis l\'entrepôt de réapprovisionnement "%s".')
                    % (transfer.route_id.name, transfer.dest_warehouse_id.name)
                )
            
            if not incoming_rule:
                raise ValidationError(
                    _('La route "%s" doit avoir au moins une règle de réception (incoming) vers l\'entrepôt source "%s".')
                    % (transfer.route_id.name, transfer.warehouse_id.name)
                )
            
            # Create pickings via Odoo's replenishment system
            # This will automatically create both delivery and receipt pickings based on route rules
            pickings = transfer._create_replenishment_pickings()
            if pickings:
                if pickings.get('delivery_picking'):
                    transfer.picking_id = pickings['delivery_picking']
                if pickings.get('receipt_picking'):
                    transfer.receipt_picking_id = pickings['receipt_picking']
            
            # Set state to 'confirmed' (En attente) - waiting for pickings to be validated
            transfer.state = 'confirmed'
        return True

    def action_send(self):
        """Legacy method - kept for backward compatibility.
        
        This method is now redundant as action_confirm() creates pickings directly.
        It's kept to avoid breaking existing workflows but redirects to action_confirm().
        """
        return self.action_confirm()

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
            partner = Partner.create({
                'name': partner_name,
                'is_company': True,
                'company_id': warehouse.company_id.id if warehouse.company_id else False,
                'comment': _("Partenaire interne pour les transferts inter-entrepôts"),
            })
        
        return partner

    def _create_replenishment_pickings(self):
        """Create delivery + receipt pickings for the transfer.

        Why manual creation:
        - We need a *predictable* 2-step flow to avoid double stock impacts:
            1) Delivery: supplier stock -> Transit
            2) Receipt : Transit -> receiver stock
        - In some databases/routes, procurement-based creation may generate only
          one picking or use generic operation types (e.g. "Livraisons"), which
          breaks the expected inter-warehouse process.
        """
        self.ensure_one()
        # Note: do NOT import/use procurement logic here; we create pickings explicitly.
        
        if not self.warehouse_id or not self.warehouse_id.lot_stock_id:
            raise ValidationError(_("L'emplacement de stock n'est pas configuré pour l'entrepôt source."))
        if not self.dest_warehouse_id:
            raise ValidationError(_("L'entrepôt de réapprovisionnement n'a pas été déterminé depuis la route."))
        
        # Resolve picking types from the selected route:
        outgoing_rule = self.route_id.rule_ids.filtered(
            lambda r: r.action == "pull"
            and r.picking_type_id
            and r.picking_type_id.code == "outgoing"
            and r.picking_type_id.warehouse_id == self.dest_warehouse_id
        )[:1]
        incoming_rule = self.route_id.rule_ids.filtered(
            lambda r: r.action == "pull"
            and r.picking_type_id
            and r.picking_type_id.code == "incoming"
            and r.picking_type_id.warehouse_id == self.warehouse_id
        )[:1]

        if not outgoing_rule or not incoming_rule:
            raise ValidationError(
                _("La route sélectionnée doit contenir une règle outgoing (fournisseur) et une règle incoming (destinataire).")
            )

        outgoing_picking_type = outgoing_rule.picking_type_id
        incoming_picking_type = incoming_rule.picking_type_id

        # Locations MUST come from the route rules to match configuration
        # (e.g. WH/Stock -> nfe2/Stock or WH/Stock -> Transit -> nfe2/Stock).
        if not outgoing_rule.location_src_id or not outgoing_rule.location_dest_id:
            raise ValidationError(_("La règle outgoing doit avoir un emplacement source et destination."))
        if not incoming_rule.location_src_id or not incoming_rule.location_dest_id:
            raise ValidationError(_("La règle incoming doit avoir un emplacement source et destination."))

        delivery_src = outgoing_rule.location_src_id
        delivery_dst = outgoing_rule.location_dest_id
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

        if not self.warehouse_id.lot_stock_id or not Location.search_count([('id', '=', receipt_dst.id), ('id', 'child_of', self.warehouse_id.lot_stock_id.id)]):
            raise ValidationError(
                _(
                    "La règle de réception doit déposer dans le stock de l'entrepôt source (ou un sous-emplacement)."
                )
            )

        # Create a procurement group only as a link (not for procurement engine).
        procurement_group = self.env["procurement.group"].create(
            {
                "name": self.name,
                "partner_id": self._get_or_create_warehouse_partner(self.warehouse_id).id,
            }
        )

        # Build descriptive origin for delivery: "Réassort - [Entrepôt source] (IWTxxxxx)"
        delivery_origin = _("Réassort - %s (%s)") % (self.warehouse_id.name, self.name)

        # Create delivery picking: according to outgoing rule (e.g. WH/Stock -> nfe2/Stock)
        delivery_picking = self.env["stock.picking"].create(
            {
                "picking_type_id": outgoing_picking_type.id,
                "location_id": delivery_src.id,
                "location_dest_id": delivery_dst.id,
                "origin": delivery_origin,
                "partner_id": self._get_or_create_warehouse_partner(self.warehouse_id).id,
                "user_id": self.user_id.id if self.user_id else False,
                "company_id": self.company_id.id,
                "group_id": procurement_group.id,
            }
        )

        # Create receipt picking: according to incoming rule (e.g. nfe2/Stock -> WH3/Stock)
        receipt_picking = self.env["stock.picking"].create(
            {
                "picking_type_id": incoming_picking_type.id,
                "location_id": receipt_src.id,
                "location_dest_id": receipt_dst.id,
                "origin": self.name,
                "partner_id": self._get_or_create_warehouse_partner(self.warehouse_id).id,
                "user_id": self.user_id.id if self.user_id else False,
                "company_id": self.company_id.id,
                "group_id": procurement_group.id,
            }
        )

        # Create moves on BOTH pickings (same products/qty), following route locations.
        Move = self.env["stock.move"]
        for line in self.transfer_line_ids:
            if not line.product_id or line.quantity <= 0:
                continue
            
            Move.create(
                {
                    "name": _("Réassort: %s") % self.warehouse_id.name,
                    "product_id": line.product_id.id,
                    "product_uom": line.product_id.uom_id.id,
                    "product_uom_qty": line.quantity,
                    "location_id": delivery_src.id,
                    "location_dest_id": delivery_dst.id,
                    "picking_id": delivery_picking.id,
                    "origin": delivery_origin,
                    "company_id": self.company_id.id,
                }
            )
            Move.create(
                {
                    "name": _("Réception: %s") % self.name,
                    "product_id": line.product_id.id,
                    "product_uom": line.product_id.uom_id.id,
                    "product_uom_qty": line.quantity,
                    "location_id": receipt_src.id,
                    "location_dest_id": receipt_dst.id,
                    "picking_id": receipt_picking.id,
                    "origin": self.name,
                    "company_id": self.company_id.id,
                }
            )

        # Confirm both pickings (creates move lines/reservations per Odoo rules)
        delivery_picking.action_confirm()
        receipt_picking.action_confirm()
        
        # Link delivery move to transfer lines (for traceability)
        for line in self.transfer_line_ids:
            if not line.product_id:
                continue
            move = delivery_picking.move_ids.filtered(lambda m: m.product_id == line.product_id)
            if move:
                line.move_id = move[0].id
        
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
