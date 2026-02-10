# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class ReturnSupplier(models.Model):
    _name = 'return.supplier'
    _description = 'Retour Fournisseur'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_return desc, name desc'

    name = fields.Char(
        string='Référence',
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: _('Nouveau'),
        tracking=True
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Fournisseur',
        required=True,
        domain=[('supplier_rank', '>', 0)],
        tracking=True,
        states={'sent': [('readonly', True)], 'in_progress': [('readonly', True)], 'done': [('readonly', True)]}
    )
    date_return = fields.Date(
        string='Date de Retour',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
        states={'sent': [('readonly', True)], 'in_progress': [('readonly', True)], 'done': [('readonly', True)]}
    )
    partner_address_id = fields.Many2one(
        'res.partner',
        string='Adresse Fournisseur',
        domain="[('parent_id', '=', partner_id), ('type', '=', 'contact')]",
        help="Adresse où les produits seront retournés",
        states={'sent': [('readonly', True)], 'in_progress': [('readonly', True)], 'done': [('readonly', True)]}
    )
    partner_phone = fields.Char(
        related='partner_id.phone',
        string='Téléphone',
        readonly=True,
        tracking=False
    )
    partner_email = fields.Char(
        related='partner_id.email',
        string='Email',
        readonly=True,
        tracking=False
    )
    state = fields.Selection(
        [
            ('draft', 'Brouillon'),
            ('confirmed', 'Confirmé'),
            ('sent', 'Envoyé au Fournisseur'),
            ('in_progress', 'En Cours'),
            ('done', 'Clôturé'),
            ('cancel', 'Annulé')
        ],
        string='État',
        default='draft',
        required=True,
        tracking=True
    )
    return_line_ids = fields.One2many(
        'return.supplier.line',
        'return_id',
        string='Lignes de Retour',
        copy=True,
        states={'sent': [('readonly', True)], 'in_progress': [('readonly', True)], 'done': [('readonly', True)]}
    )
    picking_id = fields.Many2one(
        'stock.picking',
        string='Bon de Livraison',
        readonly=True,
        copy=False,
        help="Bon de livraison créé lors de l'envoi du retour"
    )
    vendor_bill_id = fields.Many2one(
        'account.move',
        string='Avoir Fournisseur',
        readonly=True,
        copy=False,
        domain=[('move_type', '=', 'in_refund')],
        help="Avoir fournisseur créé pour les remboursements"
    )
    exchange_receipt_ids = fields.Many2many(
        'stock.picking',
        string='Bons de Réception Échange',
        compute='_compute_exchange_receipt_ids',
        store=False,
        help="Bons de réception créés pour les retours en échange"
    )
    exchange_receipt_id = fields.Many2one(
        'stock.picking',
        string='Bon de Réception Échange',
        compute='_compute_exchange_receipt_id',
        store=False,
        help="Premier bon de réception échange (pour lien bouton)"
    )
    return_receipt_ids = fields.Many2many(
        'stock.picking',
        string='Bons de Retour',
        compute='_compute_return_receipt_ids',
        store=False,
        help="Bons de retour créés pour les retours mauvaise utilisation/réparation"
    )
    return_receipt_id = fields.Many2one(
        'stock.picking',
        string='Bon de Retour',
        compute='_compute_return_receipt_id',
        store=False,
        help="Premier bon de retour (pour lien bouton)"
    )
    note = fields.Text(
        string='Notes Internes',
        states={'sent': [('readonly', True)], 'in_progress': [('readonly', True)], 'done': [('readonly', True)]}
    )
    company_id = fields.Many2one(
        'res.company',
        string='Société',
        required=True,
        readonly=True,
        default=lambda self: self.env.company
    )
    line_count = fields.Integer(
        string='Nombre de Lignes',
        compute='_compute_line_count',
        store=False
    )
    central_transfer_picking_ids = fields.Many2many(
        'stock.picking',
        'return_supplier_central_transfer_rel',
        'return_id',
        'picking_id',
        string='Transferts SAV Central',
        readonly=True,
        help="Bons de transfert internes créés pour regrouper les produits vers le SAV central."
    )
    transfer_picking_ids = fields.Many2many(
        'stock.picking',
        'return_supplier_transfer_picking_rel',
        'return_id',
        'picking_id',
        string='Bons de Transfert',
        readonly=True,
        help="Tous les bons de transfert (livraisons) créés pour ce retour."
    )
    has_refund_lines = fields.Boolean(
        string='A des Lignes Avoir',
        compute='_compute_has_lines',
        store=False
    )
    has_exchange_lines = fields.Boolean(
        string='A des Lignes Échange',
        compute='_compute_has_lines',
        store=False
    )
    has_return_lines = fields.Boolean(
        string='A des Lignes Retour',
        compute='_compute_has_lines',
        store=False
    )

    @api.depends('return_line_ids')
    def _compute_line_count(self):
        """Calcule le nombre de lignes"""
        for record in self:
            record.line_count = len(record.return_line_ids)

    @api.depends('return_line_ids.exchange_receipt_id', 'return_line_ids.refused_receipt_id')
    def _compute_exchange_receipt_ids(self):
        """Calcule tous les bons de réception (échange + refusé) depuis les lignes"""
        for record in self:
            # Collecte les bons de réception échange et refusé, évite les doublons
            lines = record.return_line_ids
            exchange_ids = lines.filtered('exchange_receipt_id').mapped('exchange_receipt_id').ids
            refused_ids = lines.filtered('refused_receipt_id').mapped('refused_receipt_id').ids
            all_ids = list({rid for rid in (exchange_ids + refused_ids)})
            record.exchange_receipt_ids = [(6, 0, all_ids)]
    
    @api.depends('return_line_ids.exchange_receipt_id', 'return_line_ids.refused_receipt_id')
    def _compute_exchange_receipt_id(self):
        """Calcule le premier bon de réception (échange ou refusé) pour lien bouton"""
        for record in self:
            lines = record.return_line_ids
            # Préfère un bon de réception échange s'il existe, sinon prend un refusé
            receipt_line = lines.filtered('exchange_receipt_id')[:1]
            if not receipt_line:
                receipt_line = lines.filtered('refused_receipt_id')[:1]
            record.exchange_receipt_id = (
                receipt_line.exchange_receipt_id.id
                if receipt_line and receipt_line.exchange_receipt_id
                else (receipt_line.refused_receipt_id.id if receipt_line else False)
            )

    @api.depends('return_line_ids.stock_move_id')
    def _compute_return_receipt_ids(self):
        """Calcule tous les bons de retour depuis les lignes avec stock_move_id"""
        for record in self:
            lines = record.return_line_ids.filtered('stock_move_id')
            # Récupère les pickings depuis les mouvements de stock (stock_move_id.picking_id)
            picking_ids = lines.mapped('stock_move_id.picking_id').ids
            # Supprime les doublons
            picking_ids = list({pid for pid in picking_ids if pid})
            record.return_receipt_ids = [(6, 0, picking_ids)]
    
    @api.depends('return_line_ids.stock_move_id')
    def _compute_return_receipt_id(self):
        """Calcule le premier bon de retour pour lien bouton"""
        for record in self:
            lines = record.return_line_ids.filtered('stock_move_id')
            if lines:
                # Récupère le premier picking depuis le mouvement de stock de la première ligne
                first_move = lines[0].stock_move_id
                record.return_receipt_id = first_move.picking_id.id if first_move and first_move.picking_id else False
            else:
                record.return_receipt_id = False

    @api.depends('return_line_ids.state', 'return_line_ids.return_type', 'return_line_ids.vendor_bill_line_id', 'return_line_ids.exchange_receipt_id', 'return_line_ids.refused_receipt_id', 'return_line_ids.stock_move_id')
    def _compute_has_lines(self):
        """Calcule les drapeaux pour la visibilité des boutons - OPTIMISÉ : itération unique"""
        for record in self:
            validated_lines = record.return_line_ids.filtered(lambda l: l.state == 'validated')
            refused_lines = record.return_line_ids.filtered(lambda l: l.state == 'refused')
            
            # Single iteration instead of multiple any() calls
            has_refund = has_exchange = has_return = False
            for line in validated_lines:
                if line.return_type == 'refund' and not line.vendor_bill_line_id:
                    has_refund = True
                elif line.return_type == 'exchange' and not line.exchange_receipt_id:
                    has_exchange = True
                elif line.return_type in ['misuse', 'repair'] and not line.stock_move_id:
                    has_return = True
                
                # Early exit if all flags found
                if has_refund and has_exchange and has_return:
                    break
            
            # Vérifie aussi les lignes refusées pour le bouton "Créer Bon de Réception"
            if not has_exchange:
                for line in refused_lines:
                    if not line.refused_receipt_id:
                        has_exchange = True
                        break
            
            record.has_refund_lines = has_refund
            record.has_exchange_lines = has_exchange
            record.has_return_lines = has_return

    @api.model
    def create(self, vals):
        if vals.get('name', _('Nouveau')) == _('Nouveau'):
            vals['name'] = self.env['ir.sequence'].next_by_code('return.supplier') or _('Nouveau')
        return super(ReturnSupplier, self).create(vals)

    def write(self, vals):
        """Empêche les modifications lorsque l'état est envoyé ou au-delà (sauf changements d'état et champs système)"""
        # Ignore la vérification si appelé depuis le système (ex: validation picking)
        if self.env.context.get('skip_readonly_check'):
            return super(ReturnSupplier, self).write(vals)
        
        # Champs toujours autorisés à être modifiés (champs système/workflow)
        # Note: return_line_ids est autorisé ici car les restrictions au niveau ligne sont appliquées dans return.supplier.line
        allowed_fields = {
            'state', 'picking_id', 'vendor_bill_id', 'transfer_picking_ids',
            'central_transfer_picking_ids', 'return_line_ids',
            'message_ids', 'message_follower_ids', 'activity_ids', 'message_main_attachment_id'
        }
        
        for record in self:
            if record.state in ['sent', 'in_progress', 'done']:
                # Vérifie si un champ non autorisé est modifié
                modified_fields = set(vals.keys()) - allowed_fields
                if modified_fields:
                    raise UserError(_(
                        'Impossible de modifier le bon de retour une fois envoyé au fournisseur.\n'
                        'Champs non modifiables : %s'
                    ) % ', '.join(modified_fields))
        
        return super(ReturnSupplier, self).write(vals)

    def action_confirm(self):
        """Confirme le bon de retour - crée les transferts internes vers le SAV central si en mode central.
        
        Cette étape est requise avant l'envoi au fournisseur lors de l'utilisation du mode de routage 'central'.
        En mode 'direct', cette étape valide simplement et passe à l'état confirmé.
        """
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_('Le bon doit être en brouillon avant de le confirmer.'))
        
        if not self.return_line_ids:
            raise UserError(_('Veuillez ajouter au moins une ligne de produit.'))

        config = self._get_route_config()
        
        # En mode SAV central, créer les bons de transfert internes vers le SAV central
        if config.get('route_mode') == 'central':
            self._apply_route_configuration()
            
            # Si des transferts ont été créés, informer l'utilisateur
            if self.central_transfer_picking_ids:
                self.write({'state': 'confirmed'})
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Transferts créés'),
                        'message': _('Les bons de transfert vers le SAV central ont été créés. '
                                   'Veuillez les valider avant d\'envoyer au fournisseur.'),
                        'type': 'info',
                        'sticky': False,
                        'next': {'type': 'ir.actions.act_window_close'},
                    }
                }
        
        # Mode direct ou pas de transferts nécessaires : passer directement à confirmé
        self.write({'state': 'confirmed'})
        return True

    def action_send(self):
        """Envoie le retour - crée le Bon de Transfert (SAV → Fournisseur) et définit l'état à ENVOYÉ
        ENVOYÉ signifie que le produit est envoyé (sorti du stock SAV vers le fournisseur)
        """
        self.ensure_one()
        if self.state not in ['confirmed']:
            raise UserError(_('Le bon doit être confirmé avant de l\'envoyer.'))

        config = self._get_route_config()
        
        # Rafraîchir les emplacements des lignes à partir du stock réel (quant par lot)
        self._refresh_lines_location_from_stock()

        # En mode SAV central, on ne peut envoyer que si tous les produits sont réellement au SAV central
        if config.get('route_mode') == 'central' and config.get('central_sav_location_id'):
            central_sav_location = self.env['stock.location'].browse(config.get('central_sav_location_id'))
            lines_to_check = self.return_line_ids.filtered(lambda l: l.product_id and l.lot_id)
            not_in_central = lines_to_check.filtered(
                lambda l: l.location_id.id != central_sav_location.id
            )
            if not_in_central:
                raise UserError(_(
                    "Impossible d'envoyer le retour au fournisseur.\n"
                    "Certains produits ne sont pas encore dans le SAV central (%s).\n\n"
                    "Veuillez d'abord valider les bons de transfert 'Transferts vers SAV central' "
                    "puis réessayer."
                ) % (central_sav_location.display_name,))

        # Create Bon de Transfert (SAV → Fournisseur)
        self._create_delivery_order()
        
        # Set state to SENT (product is sent out of SAV stock to supplier)
        self.write({'state': 'sent'})
        return True

    def action_set_in_progress(self):
        """Définit l'état à EN COURS - le produit est arrivé chez le fournisseur et est en cours de diagnostic
        EN COURS signifie que le produit est chez le fournisseur et est diagnostiqué
        """
        self.ensure_one()
        if self.state != 'sent':
            raise UserError(_('Le bon doit être envoyé (état: Envoyé) avant de passer à En cours.'))
        
        self.write({'state': 'in_progress'})
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def _get_route_config(self):
        """Récupère la configuration de routage globale depuis les paramètres système"""
        route_mode = self.env['ir.config_parameter'].sudo().get_param('return_to_supplier.route_mode', 'direct')
        central_sav_location_id = self.env['ir.config_parameter'].sudo().get_param('return_to_supplier.central_sav_location_id', False)
        supplier_picking_type_id = self.env['ir.config_parameter'].sudo().get_param('return_to_supplier.supplier_picking_type_id', False)
        
        return {
            'route_mode': route_mode,
            'central_sav_location_id': int(central_sav_location_id) if central_sav_location_id else False,
            'supplier_picking_type_id': int(supplier_picking_type_id) if supplier_picking_type_id else False,
        }

    def _refresh_lines_location_from_stock(self):
        """Actualise le location_id de chaque ligne basé sur le stock.quant actuel pour son lot.

        C'est important surtout lors de l'utilisation du routage SAV central :
        - les pickings de transfert interne déplacent le stock, puis l'envoi récupérera depuis le vrai dernier emplacement.
        """
        StockQuant = self.env['stock.quant']
        config = self._get_route_config()
        central_sav_location_id = config.get('central_sav_location_id')
        
        for line in self.return_line_ids:
            if not line.lot_id or not line.product_id:
                continue
            quants = StockQuant.search([
                ('lot_id', '=', line.lot_id.id),
                ('product_id', '=', line.product_id.id),
                ('company_id', '=', self.company_id.id),
                ('quantity', '>', 0),
            ], order='in_date desc')
            if not quants:
                continue

            quant_to_use = quants[0]
            # En mode SAV central, on privilégie le quant dans le SAV central si présent
            if config.get('route_mode') == 'central' and central_sav_location_id:
                central_quants = quants.filtered(lambda q: q.location_id.id == central_sav_location_id)
                if central_quants:
                    quant_to_use = central_quants[0]

            if quant_to_use.location_id:
                line.location_id = quant_to_use.location_id.id

    def action_refresh_locations(self):
        """Action bouton pour actualiser les emplacements des lignes depuis les données stock.quant réelles.
        
        Appelez ceci après validation des transferts internes pour mettre à jour les emplacements
        sur les lignes de retour pour refléter les positions réelles du stock.
        """
        self.ensure_one()
        self._refresh_lines_location_from_stock()
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def _create_delivery_order(self):
        """Crée un bon de livraison direct depuis l'emplacement source vers le fournisseur (étape unique)."""
        self.ensure_one()

        # Find outgoing picking type (delivery to supplier) - use configured one if set
        config = self._get_route_config()
        picking_type = False
        if config.get('supplier_picking_type_id'):
            picking_type = self.env['stock.picking.type'].browse(config.get('supplier_picking_type_id'))
        if not picking_type:
            picking_type = self.env['stock.picking.type'].search([
                ('code', '=', 'outgoing'),
                ('warehouse_id.company_id', '=', self.company_id.id)
            ], limit=1)
        
        if not picking_type:
            raise UserError(_('Aucun type de prélèvement sortant trouvé. Veuillez configurer les paramètres de l\'entrepôt ou le type d\'opération fournisseur sur ce bon.'))
        
        # Get supplier location (final destination)
        supplier_location = self.env['stock.location'].search([
            ('usage', '=', 'supplier'),
            ('company_id', '=', self.company_id.id)
        ], limit=1)
        
        if not supplier_location:
            # Use default supplier location
            supplier_location = self.env.ref('stock.stock_location_suppliers', raise_if_not_found=False)
            if not supplier_location:
                raise UserError(_('Aucun emplacement fournisseur trouvé. Veuillez configurer les emplacements de stock.'))
        
        # Use partner_address if specified, otherwise use main partner
        partner_for_picking = self.partner_address_id.id if self.partner_address_id else self.partner_id.id

        # Filter valid lines first - OPTIMIZED
        valid_lines = self.return_line_ids.filtered(lambda l: l.product_id and l.lot_id and l.location_id)
        if not valid_lines:
            return False

        # Group lines by source location
        lines_by_location = {}
        for line in valid_lines:
            loc_id = line.location_id.id
            if not loc_id:
                continue
            if loc_id not in lines_by_location:
                lines_by_location[loc_id] = self.env['return.supplier.line']
            lines_by_location[loc_id] |= line

        StockPicking = self.env['stock.picking']
        StockMove = self.env['stock.move']
        StockMoveLine = self.env['stock.move.line']

        all_pickings = self.env['stock.picking']

        for loc_id, lines in lines_by_location.items():
            source_location = self.env['stock.location'].browse(loc_id)
            
            # Create single-step delivery: Source → Supplier
            picking_vals = {
                'partner_id': partner_for_picking,
                'picking_type_id': picking_type.id,
                'location_id': source_location.id,
                'location_dest_id': supplier_location.id,
                'origin': self.name,
                'company_id': self.company_id.id,
                'note': _('Retour fournisseur : %s') % self.name,
            }
            picking = StockPicking.create(picking_vals)
            all_pickings |= picking

            move_vals_list = []

            for line in lines:
                # Single move: Source → Supplier
                move_vals_list.append({
                    'name': _('Retour fournisseur : %s') % line.product_id.name,
                    'product_id': line.product_id.id,
                    'product_uom_qty': 1.0,
                    'product_uom': line.product_id.uom_id.id,
                    'picking_id': picking.id,
                    'location_id': line.location_id.id,
                    'location_dest_id': supplier_location.id,
                    'origin': self.name,
                    'company_id': self.company_id.id,
                })

            if not move_vals_list:
                continue

            # Create moves
            moves = StockMove.create(move_vals_list)

            # Create move lines (with lot/serial)
            move_line_vals_list = []
            for idx, line in enumerate(lines):
                move = moves[idx]
                move_line_vals_list.append({
                    'move_id': move.id,
                    'product_id': line.product_id.id,
                    'product_uom_id': line.product_id.uom_id.id,
                    'location_id': line.location_id.id,
                    'location_dest_id': supplier_location.id,
                    'lot_id': line.lot_id.id,
                    'lot_name': line.lot_id.name,
                    'reserved_uom_qty': 1.0,
                    'qty_done': 1.0,
                    'picking_id': picking.id,
                })

            StockMoveLine.create(move_line_vals_list)

            # Confirm moves (ready to be validated)
            moves._action_confirm()

        # Link all pickings to the return order
        if all_pickings:
            # Main field (compatibility) - use first picking
            self.picking_id = all_pickings[0].id if all_pickings else False
            # All transfer pickings
            self.transfer_picking_ids = [(6, 0, all_pickings.ids)]

        # Return the first picking
        return all_pickings and all_pickings[0] or False

    def _apply_route_configuration(self):
        """Applique la configuration de routage pour les produits avant l'envoi au fournisseur.

        - Mode 'central': crée des bons de transfert internes depuis chaque emplacement SAV vers le SAV central,
          puis met à jour l'emplacement des lignes vers le SAV central.
        - Mode 'direct': aucun traitement supplémentaire, les produits partiront directement de leurs emplacements actuels.
        """
        for record in self:
            # La configuration ne s'applique qu'en brouillon
            if record.state != 'draft':
                continue

            config = record._get_route_config()
            if config.get('route_mode') != 'central':
                # Mode direct : rien à faire ici
                continue

            central_sav_location_id = config.get('central_sav_location_id')
            if not central_sav_location_id:
                raise UserError(_('Veuillez définir un SAV central dans la configuration globale du module.'))

            central_sav_location = record.env['stock.location'].browse(central_sav_location_id)

            # Si des transferts vers SAV central existent déjà et ne sont pas terminés,
            # on les annule et on les supprime pour éviter les doublons lors d'une nouvelle application.
            if record.central_transfer_picking_ids:
                existing_to_reset = record.central_transfer_picking_ids.filtered(
                    lambda p: p.state not in ('done', 'cancel')
                )
                if existing_to_reset:
                    existing_to_reset.action_cancel()
                    existing_to_reset.unlink()
                # Réinitialiser le lien, il sera recréé plus bas si nécessaire
                record.central_transfer_picking_ids = [(5, 0, 0)]

            # Lignes concernées : celles qui ont un produit, un lot et un emplacement différent du SAV central
            # (ne pas recréer de transfert pour les produits déjà au SAV central)
            lines_to_transfer = record.return_line_ids.filtered(
                lambda l: l.product_id
                and l.lot_id
                and l.location_id
                and l.location_id.id
                and l.location_id.id != central_sav_location_id
            )
            if not lines_to_transfer:
                continue

            # Regrouper les lignes par emplacement source
            lines_by_location = {}
            for line in lines_to_transfer:
                # Sauter explicitement les lignes déjà au SAV central par sécurité
                if line.location_id.id == central_sav_location_id:
                    continue
                loc_id = line.location_id.id
                if loc_id not in lines_by_location:
                    lines_by_location[loc_id] = record.env['return.supplier.line']
                lines_by_location[loc_id] |= line

            # Type de picking interne
            picking_type = record.env['stock.picking.type'].search([
                ('code', '=', 'internal'),
                ('warehouse_id.company_id', '=', record.company_id.id)
            ], limit=1)
            if not picking_type:
                picking_type = record.env['stock.picking.type'].search([
                    ('code', '=', 'internal'),
                    ('company_id', '=', record.company_id.id)
                ], limit=1)
            if not picking_type:
                raise UserError(_('Aucun type de prélèvement interne trouvé pour les transferts vers le SAV central.'))

            StockPicking = record.env['stock.picking']
            StockMove = record.env['stock.move']
            StockMoveLine = record.env['stock.move.line']

            # Créer un picking par emplacement source
            pickings_by_location = {}
            central_pickings = StockPicking.browse()
            for loc_id in lines_by_location.keys():
                picking_vals = {
                    'partner_id': False,
                    'picking_type_id': picking_type.id,
                    'location_id': loc_id,
                    'location_dest_id': central_sav_location_id,
                    'origin': _('Regroupement vers SAV central depuis retour : %s') % record.name,
                    'company_id': record.company_id.id,
                    'note': _('Transfert interne vers SAV central pour le retour %s') % record.name,
                }
                picking = StockPicking.create(picking_vals)
                pickings_by_location[loc_id] = picking
                central_pickings |= picking

            move_vals_list = []
            move_line_vals_list = []
            all_moves = StockMove.browse()

            # Préparer tous les mouvements et lignes de mouvement en une seule passe pour la performance
            for loc_id, lines in lines_by_location.items():
                picking = pickings_by_location[loc_id]
                for line in lines:
                    move_vals_list.append({
                        'name': _('Transfert vers SAV central : %s') % line.product_id.name,
                        'product_id': line.product_id.id,
                        'product_uom_qty': 1.0,
                        'product_uom': line.product_id.uom_id.id,
                        'picking_id': picking.id,
                        'location_id': loc_id,
                        'location_dest_id': central_sav_location_id,
                        'origin': record.name,
                        'company_id': record.company_id.id,
                    })

            if not move_vals_list:
                continue

            moves = StockMove.create(move_vals_list)
            all_moves |= moves

            # Associer les mouvements aux lignes et préparer les move lines
            move_index = 0
            for loc_id, lines in lines_by_location.items():
                picking = pickings_by_location[loc_id]
                for line in lines:
                    move = moves[move_index]
                    move_index += 1
                    move_line_vals_list.append({
                        'move_id': move.id,
                        'product_id': line.product_id.id,
                        'product_uom_id': line.product_id.uom_id.id,
                        'location_id': loc_id,
                        'location_dest_id': central_sav_location_id,
                        'lot_id': line.lot_id.id,
                        'lot_name': line.lot_id.name,
                        'reserved_uom_qty': 1.0,
                        'qty_done': 0.0,
                        'picking_id': picking.id,
                    })

            # Créer les lignes de mouvement mais laisser le transfert à faire manuellement
            if move_line_vals_list:
                StockMoveLine.create(move_line_vals_list)

            # Mettre les mouvements en état "En attente" uniquement
            if all_moves:
                all_moves._action_confirm()

            # Lier les bons de transfert internes au retour pour les voir dans le bouton stat
            if central_pickings:
                record.central_transfer_picking_ids = [(6, 0, central_pickings.ids)]

                # Log dans le chatter du bon de retour
                picking_names = ', '.join(central_pickings.mapped('name'))
                record.message_post(
                    body=_("Transferts internes vers le SAV central créés : <b>%s</b>.") % picking_names
                )

    def action_cancel(self):
        """Annule le retour"""
        self.write({'state': 'cancel'})
        return True

    def action_done(self):
        """Clôture le retour"""
        self.ensure_one()
        # Check if all lines are processed
        unprocessed_lines = self.return_line_ids.filtered(
            lambda l: l.return_type == 'refund' and not l.vendor_bill_line_id
        )
        unprocessed_lines += self.return_line_ids.filtered(
            # For exchange, we only require the receipt picking to be created
            lambda l: l.return_type == 'exchange' and not l.exchange_receipt_id
        )
        unprocessed_lines += self.return_line_ids.filtered(
            lambda l: l.return_type == 'pending'
        )
        
        if unprocessed_lines:
            return_type_labels = {'pending': 'En attente', 'refund': 'Avoir', 'exchange': 'Rechange (Échange)', 'repair': 'Réparation', 'misuse': 'Mauvaise utilisation'}
            raise UserError(_(
                'Impossible de clôturer le retour. Certaines lignes ne sont pas encore traitées :\n%s'
            ) % '\n'.join(['- %s (%s)' % (l.product_id.name, return_type_labels.get(l.return_type, l.return_type)) for l in unprocessed_lines]))
        
        self.write({'state': 'done'})
        return True

    def action_reset_to_draft(self):
        """Réinitialise à brouillon"""
        self.write({'state': 'draft'})
        return True

    def action_validate_all_lines(self):
        """Valide toutes les lignes en attente - peut uniquement être fait après l'envoi du bon de retour (en cours)"""
        self.ensure_one()
        
        # Check that return order has been sent (in_progress) - supplier has received and examined the products
        if self.state != 'in_progress':
            raise UserError(_('Le bon doit être envoyé au fournisseur (état: En cours) avant de valider les lignes. Le fournisseur doit d\'abord recevoir et examiner les produits.'))
        
        pending_lines = self.return_line_ids.filtered(lambda l: l.state == 'pending')
        if not pending_lines:
            raise UserError(_('Aucune ligne en attente à valider.'))
        
        errors = []
        for line in pending_lines:
            try:
                line.action_validate()
            except (ValidationError, UserError) as e:
                errors.append(_('Ligne %s : %s') % (line.product_id.name or _('Inconnu'), str(e)))
        
        if errors:
            raise UserError(_('Certaines lignes n\'ont pas pu être validées :\n\n%s') % '\n'.join(errors))
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Succès'),
                'message': _('%d ligne(s) validée(s) avec succès.') % len(pending_lines),
                'type': 'success',
                'sticky': False,
            }
        }

    def action_create_refunds(self):
        """Crée un seul avoir fournisseur pour toutes les lignes validées avec return_type = 'refund'"""
        self.ensure_one()
        
        if self.state != 'in_progress':
            raise UserError(_('Le bon doit être en cours (état: En cours) avant de créer les avoirs.'))
        
        # Get validated lines with return_type = 'refund' and no vendor_bill_line_id yet
        refund_lines = self.return_line_ids.filtered(
            lambda l: l.state == 'validated' 
            and l.return_type == 'refund' 
            and not l.vendor_bill_line_id
        )
        
        if not refund_lines:
            raise UserError(_('Aucune ligne validée avec type de retour "Avoir" à traiter.'))
        
        # Get currency - use purchase order currency if available, otherwise use company currency
        currency_id = self.company_id.currency_id.id
        if refund_lines[0].purchase_order_id:
            currency_id = refund_lines[0].purchase_order_id.currency_id.id
        
        # Create a single refund move for all lines
        move_vals = {
            'move_type': 'in_refund',
            'partner_id': self.partner_id.id,
            'invoice_date': fields.Date.context_today(self),
            'invoice_origin': self.name,
            'ref': self.name,
            'company_id': self.company_id.id,
            'currency_id': currency_id,
        }
        
        move = self.env['account.move'].create(move_vals)
        
        # Preload product relations to avoid N+1 queries - OPTIMIZED
        refund_lines.mapped('product_id')  # Preload products
        refund_lines.mapped('product_id.categ_id')  # Preload categories
        
        # Prepare move lines and line updates - collect all data first
        move_line_vals_list = []
        line_updates = {}  # {line_id: vendor_bill_line_id}
        
        for line in refund_lines:
            # Get price - use purchase order price if available, otherwise use product standard price or 0.0
            price_unit = 0.0
            if line.purchase_order_line_id:
                price_unit = line.purchase_order_line_id.price_unit
            elif line.product_id:
                price_unit = line.product_id.standard_price or 0.0
            
            account = line.product_id.property_account_expense_id or line.product_id.categ_id.property_account_expense_categ_id
            if not account:
                raise UserError(_('Veuillez configurer le compte de charge pour le produit %s.') % line.product_id.name)
            
            move_line_vals_list.append({
                'move_id': move.id,
                'product_id': line.product_id.id,
                'name': _('Retour fournisseur : %s - Lot/Série : %s') % (line.product_id.name, line.lot_id.name),
                'quantity': 1.0,
                'price_unit': price_unit,
                'account_id': account.id,
                'product_uom_id': line.product_id.uom_id.id,
            })
            line_updates[line.id] = None  # Will be filled after creating move lines
        
        # Bulk create all move lines - OPTIMIZED
        move_lines = self.env['account.move.line'].with_context(check_move_validity=False).create(move_line_vals_list)
        
        # Map move lines to lines by index - OPTIMIZED
        for idx, line in enumerate(refund_lines):
            line_updates[line.id] = move_lines[idx].id
        
        # Bulk write vendor_bill_line_id - OPTIMIZED (single query instead of N)
        for line in refund_lines:
            line.vendor_bill_line_id = line_updates[line.id]
        
        # Lier l'avoir au bon de retour
        if not self.vendor_bill_id:
            self.write({'vendor_bill_id': move.id})
        
        # Valider l'avoir (Odoo 16 recalcule automatiquement les totaux)
        move.action_post()

        # Log dans le chatter du bon de retour
        self.message_post(
            body=_("Avoir fournisseur créé : <b>%s</b>.") % (move.name or '')
        )
        
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def action_create_receipts(self):
        """Crée un seul Bon de Réception (picking entrant) pour toutes les lignes validées avec return_type = 'exchange' 
        ou pour les lignes refusées (state = 'refused')."""
        self.ensure_one()

        if self.state != 'in_progress':
            raise UserError(_('Le bon doit être en cours (état: En cours) avant de créer les bons de réception.'))

        # Get validated lines with return_type = 'exchange' and no exchange_receipt_id yet
        exchange_lines = self.return_line_ids.filtered(
            lambda l: l.state == 'validated'
            and l.return_type == 'exchange'
            and not l.exchange_receipt_id
        )
        
        # Get refused lines with no refused_receipt_id yet
        refused_lines = self.return_line_ids.filtered(
            lambda l: l.state == 'refused'
            and not l.refused_receipt_id
        )
        
        # Combine both types of lines
        all_lines = exchange_lines | refused_lines

        if not all_lines:
            raise UserError(_('Aucune ligne validée avec type de retour "Rechange" ou ligne refusée à traiter.'))

        # Find incoming picking type (Réception depuis fournisseur)
        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'incoming'),
            ('warehouse_id.company_id', '=', self.company_id.id)
        ], limit=1)

        if not picking_type:
            picking_type = self.env['stock.picking.type'].search([
                ('code', '=', 'incoming'),
                ('company_id', '=', self.company_id.id)
            ], limit=1)

        if not picking_type:
            raise UserError(_('Aucun type de prélèvement entrant trouvé. Veuillez configurer les paramètres de l\'entrepôt.'))

        # Get supplier location
        supplier_location = self.env['stock.location'].search([
            ('usage', '=', 'supplier'),
            ('company_id', '=', self.company_id.id)
        ], limit=1)

        if not supplier_location:
            supplier_location = self.env.ref('stock.stock_location_suppliers', raise_if_not_found=False)
            if not supplier_location:
                raise UserError(_('Aucun emplacement fournisseur trouvé.'))

        # Get destination location (stock)
        dest_location = picking_type.default_location_dest_id
        if not dest_location:
            dest_location = self.env['stock.location'].search([
                ('usage', '=', 'internal'),
                ('company_id', '=', self.company_id.id)
            ], limit=1)

        if not dest_location:
            raise UserError(_('Aucun emplacement de destination configuré pour le type de prélèvement entrant.'))

        # Create a single Bon de Réception for all lines (exchange + refused)
        # Determine origin and note based on line types
        if exchange_lines and refused_lines:
            origin = _('Réception échange et refus depuis retour : %s') % self.name
            note = _('Bon de Réception - Retour échange et refus : %s') % self.name
        elif refused_lines:
            origin = _('Réception refus depuis retour : %s') % self.name
            note = _('Bon de Réception - Retour refusé : %s') % self.name
        else:
            origin = _('Réception échange depuis retour : %s') % self.name
            note = _('Bon de Réception - Retour échange : %s') % self.name
        
        receipt_picking_vals = {
            'partner_id': self.partner_id.id,
            'picking_type_id': picking_type.id,
            'location_id': supplier_location.id,
            'location_dest_id': dest_location.id,
            'origin': origin,
            'company_id': self.company_id.id,
            'note': note,
        }

        receipt_picking = self.env['stock.picking'].create(receipt_picking_vals)

        # Prepare moves and move lines
        move_vals_list = []
        move_line_vals_list = []

        for line in all_lines:
            # Determine move name based on line type
            if line.state == 'refused':
                move_name = _('Réception Refus : %s') % line.product_id.name
            else:
                move_name = _('Réception Échange : %s') % line.product_id.name
                
            move_vals_list.append({
                'name': move_name,
                'product_id': line.product_id.id,
                'product_uom_qty': 1.0,
                'product_uom': line.product_id.uom_id.id,
                'picking_id': receipt_picking.id,
                'location_id': supplier_location.id,
                'location_dest_id': dest_location.id,
                'origin': origin,
                'company_id': self.company_id.id,
            })

        moves = self.env['stock.move'].create(move_vals_list)

        for idx, line in enumerate(all_lines):
            move = moves[idx]
            move_line_vals_list.append({
                'move_id': move.id,
                'product_id': line.product_id.id,
                'product_uom_id': line.product_id.uom_id.id,
                'location_id': supplier_location.id,
                'location_dest_id': dest_location.id,
                'lot_id': line.lot_id.id,
                'lot_name': line.lot_id.name,
                'reserved_uom_qty': 1.0,
                'qty_done': 0.0,
                'picking_id': receipt_picking.id,
            })

        self.env['stock.move.line'].create(move_line_vals_list)

        # Link receipt picking to lines (for navigation)
        # Exchange lines get exchange_receipt_id, refused lines get refused_receipt_id
        for line in exchange_lines:
            line.exchange_receipt_id = receipt_picking.id
        for line in refused_lines:
            line.refused_receipt_id = receipt_picking.id

        # Log dans le chatter du bon de retour
        self.message_post(
            body=_("Bon de Réception créé : <b>%s</b>.") % (receipt_picking.name or '')
        )

        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def action_create_return_pickings(self):
        """Crée un seul Bon de Retour (picking entrant) pour toutes les lignes validées avec return_type = 'misuse' ou 'repair'.
        Ceci crée un picking de réception depuis le fournisseur vers l'emplacement SAV central.
        """
        self.ensure_one()
        
        if self.state != 'in_progress':
            raise UserError(_('Le bon doit être en cours (état: En cours) avant de créer les bons de retour.'))
        
        # Get validated lines with return_type = 'misuse' or 'repair' and no stock_move_id yet
        return_lines = self.return_line_ids.filtered(
            lambda l: l.state == 'validated' 
            and l.return_type in ['misuse', 'repair']
            and not l.stock_move_id
        )
        
        if not return_lines:
            raise UserError(_('Aucune ligne validée avec type de retour "Mauvaise utilisation" ou "Réparation" à traiter.'))
        
        # Find incoming picking type (Réception depuis fournisseur)
        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'incoming'),
            ('warehouse_id.company_id', '=', self.company_id.id)
        ], limit=1)
        
        if not picking_type:
            picking_type = self.env['stock.picking.type'].search([
                ('code', '=', 'incoming'),
                ('company_id', '=', self.company_id.id)
            ], limit=1)
        
        if not picking_type:
            raise UserError(_('Aucun type de prélèvement entrant trouvé. Veuillez configurer les paramètres de l\'entrepôt.'))
        
        # Get supplier location (source - products coming FROM supplier)
        supplier_location = self.env['stock.location'].search([
            ('usage', '=', 'supplier'),
            ('company_id', '=', self.company_id.id)
        ], limit=1)
        
        if not supplier_location:
            supplier_location = self.env.ref('stock.stock_location_suppliers', raise_if_not_found=False)
            if not supplier_location:
                raise UserError(_('Aucun emplacement fournisseur trouvé.'))
        
        # Get destination location - central SAV from config, or default from picking type
        config = self._get_route_config()
        dest_location = False
        
        if config.get('central_sav_location_id'):
            dest_location = self.env['stock.location'].browse(config.get('central_sav_location_id'))
            if not dest_location.exists():
                dest_location = False
        
        if not dest_location:
            # Fallback to default destination from picking type
            dest_location = picking_type.default_location_dest_id
        
        if not dest_location:
            # Last fallback: search for any internal location
            dest_location = self.env['stock.location'].search([
                ('usage', '=', 'internal'),
                ('company_id', '=', self.company_id.id)
            ], limit=1)
        
        if not dest_location:
            raise UserError(_('Aucun emplacement de destination (SAV central) configuré. Veuillez configurer le routage.'))
        
        # Create a single Bon de Retour (incoming picking) for all return lines
        receipt_picking_vals = {
            'partner_id': self.partner_id.id,
            'picking_type_id': picking_type.id,
            'location_id': supplier_location.id,
            'location_dest_id': dest_location.id,
            'origin': _('Bon de Retour depuis retour : %s') % self.name,
            'company_id': self.company_id.id,
            'note': _('Bon de Retour - Retour %s : %s') % (return_lines[0].return_type, self.name),
        }
        
        receipt_picking = self.env['stock.picking'].create(receipt_picking_vals)
        
        # Prepare moves and move lines
        move_vals_list = []
        move_line_vals_list = []
        
        for line in return_lines:
            move_vals_list.append({
                'name': _('Bon de Retour : %s') % line.product_id.name,
                'product_id': line.product_id.id,
                'product_uom_qty': 1.0,
                'product_uom': line.product_id.uom_id.id,
                'picking_id': receipt_picking.id,
                'location_id': supplier_location.id,
                'location_dest_id': dest_location.id,
                'origin': _('Bon de Retour depuis retour : %s') % self.name,
                'company_id': self.company_id.id,
            })
        
        moves = self.env['stock.move'].create(move_vals_list)
        
        for idx, line in enumerate(return_lines):
            move = moves[idx]
            move_line_vals_list.append({
                'move_id': move.id,
                'product_id': line.product_id.id,
                'product_uom_id': line.product_id.uom_id.id,
                'location_id': supplier_location.id,
                'location_dest_id': dest_location.id,
                'lot_id': line.lot_id.id if line.lot_id else False,
                'lot_name': line.lot_id.name if line.lot_id else False,
                'reserved_uom_qty': 0.0,  # No reservation needed - products coming FROM supplier
                'qty_done': 0.0,  # Not done yet - needs manual validation
                'picking_id': receipt_picking.id,
            })
        
        self.env['stock.move.line'].create(move_line_vals_list)
        
        # Confirm moves (ready to be validated manually)
        moves._action_confirm()
        
        # Link receipt picking to lines (for navigation) - store move_id on line
        for idx, line in enumerate(return_lines):
            line.stock_move_id = moves[idx].id

        # Log dans le chatter du bon de retour
        self.message_post(
            body=_("Bon de Retour créé : <b>%s</b>.") % (receipt_picking.name or '')
        )
        
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
    
    def action_view_delivery(self):
        """Ouvre la liste des pickings de transfert (livraisons) pour ce retour"""
        self.ensure_one()
        if not self.transfer_picking_ids:
            raise UserError(_('Aucun bon de livraison trouvé.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Bons de Livraison'),
            'res_model': 'stock.picking',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.transfer_picking_ids.ids)],
            'target': 'current',
        }

    def action_view_central_transfers(self):
        """Ouvre les transferts internes vers le SAV central pour ce retour"""
        self.ensure_one()
        if not self.central_transfer_picking_ids:
            raise UserError(_('Aucun bon de transfert vers le SAV central trouvé.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Transferts vers SAV central'),
            'res_model': 'stock.picking',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.central_transfer_picking_ids.ids)],
            'target': 'current',
        }
    
    def action_view_exchange_receipt(self):
        """Ouvre la vue formulaire du picking de réception échange"""
        self.ensure_one()
        if not self.exchange_receipt_id:
            raise UserError(_('Aucun bon de réception trouvé.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Bon de Réception'),
            'res_model': 'stock.picking',
            'res_id': self.exchange_receipt_id.id,
            'view_mode': 'form',
            'target': 'current',
        }
    
    def action_view_return_receipt(self):
        """Ouvre la vue formulaire du picking de retour (bon de retour)"""
        self.ensure_one()
        if not self.return_receipt_id:
            raise UserError(_('Aucun bon de retour trouvé.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Bon de Retour'),
            'res_model': 'stock.picking',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.return_receipt_ids.ids)],
            'target': 'current',
        }
    
    def action_view_credit_note(self):
        """Ouvre la vue formulaire de l'avoir fournisseur"""
        self.ensure_one()
        if not self.vendor_bill_id:
            raise UserError(_('Aucun avoir trouvé.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Avoir Fournisseur'),
            'res_model': 'account.move',
            'res_id': self.vendor_bill_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

