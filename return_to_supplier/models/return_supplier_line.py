# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class ReturnSupplierLine(models.Model):
    _name = 'return.supplier.line'
    _description = 'Ligne Retour Fournisseur'
    _order = 'return_id, id'

    return_id = fields.Many2one(
        'return.supplier',
        string='Bon de Retour',
        required=True,
        ondelete='cascade',
        index=True
    )
    return_state = fields.Selection(
        related='return_id.state',
        string='État du Bon de Retour',
        readonly=True,
        store=False
    )
    product_id = fields.Many2one(
        'product.product',
        string='Produit',
        required=False,
        domain="[('type', 'in', ['product', 'consu'])]",
        readonly=True
    )
    lot_id = fields.Many2one(
        'stock.lot',
        string='Lot/Numéro de Série',
        domain="[('product_id', '=', product_id)]",
        required=True
    )
    location_id = fields.Many2one(
        'stock.location',
        string='Emplacement Actuel',
        required=True,
        domain="[('usage', '=', 'internal')]"
    )
    return_type = fields.Selection(
        [
            ('pending', 'En attente'),
            ('refund', 'Avoir'),
            ('exchange', 'Rechange (Échange)'),
            ('repair', 'Réparation'),
            ('misuse', 'Mauvaise utilisation')
        ],
        string='Type de Retour',
        required=True,
        default='pending',
        help="Le type de retour sera défini par l'agent SAV après validation de la ligne. Utilisez les boutons dans le header pour créer les documents selon le type."
    )
    state = fields.Selection(
        [
            ('pending', 'En Attente'),
            ('validated', 'Validé'),
            ('refused', 'Refusé')
        ],
        string='État de Validation',
        default='pending',
        required=True
    )
    attachment_ids = fields.Many2many(
        'ir.attachment',
        'return_supplier_line_attachment_rel',
        'line_id',
        'attachment_id',
        string='Pièces Jointes',
        help="Photos, rapports SAV, preuves, etc."
    )
    attachment_count = fields.Integer(
        string='Nombre de Pièces Jointes',
        compute='_compute_attachment_count',
        store=False
    )
    comment = fields.Text(
        string='Commentaire Interne'
    )
    purchase_order_id = fields.Many2one(
        'purchase.order',
        string='Bon de Commande',
        readonly=True,
        help="Bon de commande d'origine pour ce produit"
    )
    purchase_order_line_id = fields.Many2one(
        'purchase.order.line',
        string='Ligne de Bon de Commande',
        readonly=True
    )
    stock_move_id = fields.Many2one(
        'stock.move',
        string='Mouvement de Stock',
        readonly=True,
        help="Mouvement de stock créé pour ce retour"
    )
    vendor_bill_line_id = fields.Many2one(
        'account.move.line',
        string='Ligne Avoir',
        readonly=True,
        help="Ligne d'avoir créée pour les remboursements"
    )
    vendor_bill_id = fields.Many2one(
        'account.move',
        string='Avoir Fournisseur',
        related='vendor_bill_line_id.move_id',
        readonly=True,
        store=False
    )
    processed = fields.Boolean(
        string='Traité',
        compute='_compute_processed',
        store=False,
        help="Indique si cette ligne a été traitée par le fournisseur"
    )
    return_type_readonly = fields.Boolean(
        string='Type de Retour en Lecture Seule',
        compute='_compute_return_type_readonly',
        store=False,
        help="Indique si le champ return_type doit être en lecture seule"
    )
    exchange_picking_id = fields.Many2one(
        'stock.picking',
        string='Transfert Échange',
        readonly=True,
        help="Picking de transfert créé pour les échanges (Fournisseur → Stock)"
    )
    exchange_receipt_id = fields.Many2one(
        'stock.picking',
        string='Bon de Réception Échange',
        readonly=True,
        help="Picking de réception créé pour les échanges (Bon de Réception)"
    )
    refused_receipt_id = fields.Many2one(
        'stock.picking',
        string='Bon de Réception Refusé',
        readonly=True,
        help="Picking de réception créé lorsque la ligne est refusée (Bon de Réception)"
    )

    def _auto_fill_from_lot(self, lot, vals):
        """Méthode helper pour auto-remplir produit, emplacement et bon de commande depuis le lot - OPTIMISÉ
        Auto-remplit uniquement si le lot est valide : produit acheté auprès du même fournisseur, lot dans un emplacement interne de la société, etc.
        """
        # Get return_id to check supplier - required for validation
        return_id = vals.get('return_id')
        if not return_id and hasattr(self, 'return_id') and self.return_id:
            return_id = self.return_id.id
        if not return_id:
            # Cannot validate without return_id, skip auto-fill
            return
        
        return_record = self.env['return.supplier'].browse(return_id)
        if not return_record or not return_record.partner_id:
            # Cannot validate without supplier, skip auto-fill
            return
        
        # Auto-fill product
        if not vals.get('product_id') and lot.product_id:
            vals['product_id'] = lot.product_id.id
        
        # Find purchase order for this lot - optimized query
        purchase_order_id = None
        purchase_order_line_id = None
        if not vals.get('purchase_order_id'):
            move_line = self.env['stock.move.line'].search([
                ('lot_id', '=', lot.id),
                ('picking_id.picking_type_id.code', '=', 'incoming')
            ], order='date desc', limit=1)
            if move_line and move_line.move_id.purchase_line_id:
                purchase_order_line_id = move_line.move_id.purchase_line_id.id
                purchase_order_id = move_line.move_id.purchase_line_id.order_id.id
        
        # CRITICAL: Check supplier match BEFORE auto-filling
        # Only auto-fill if product was purchased from the same supplier
        if purchase_order_id:
            purchase_order = self.env['purchase.order'].browse(purchase_order_id)
            if purchase_order.partner_id != return_record.partner_id:
                # Product was purchased from different supplier - DO NOT auto-fill
                # This will be caught by constraint validation later
                return
        
        # Auto-fill purchase order (only if supplier matches)
        if purchase_order_id:
            vals['purchase_order_line_id'] = purchase_order_line_id
            vals['purchase_order_id'] = purchase_order_id
        
        # Auto-fill location - optimized with single query
        # Verify location is internal and belongs to the same company
        if not vals.get('location_id'):
            quant = self.env['stock.quant'].search([
                ('lot_id', '=', lot.id),
                ('quantity', '>', 0)
            ], limit=1, order='in_date desc')
            if quant:
                location = quant.location_id
                # Verify location is internal and belongs to the same company (valid for returns)
                if location.usage == 'internal' and location.company_id.id == return_record.company_id.id:
                    vals['location_id'] = location.id
            else:
                # Fallback: try move lines (less frequent)
                move_line = self.env['stock.move.line'].search([
                    ('lot_id', '=', lot.id)
                ], order='date desc', limit=1)
                if move_line and move_line.location_dest_id:
                    location = move_line.location_dest_id
                    # Verify location is internal and belongs to the same company
                    if location.usage == 'internal' and location.company_id.id == return_record.company_id.id:
                        vals['location_id'] = location.id

    @api.model
    def create(self, vals):
        """Auto-remplit produit, emplacement et bon de commande depuis le lot lors de la création
        Autorise uniquement la création si le bon de retour est en état brouillon ou confirmé
        """
        # Vérifie si le bon de retour permet l'ajout de lignes - blocage après envoi
        if 'return_id' in vals:
            return_record = self.env['return.supplier'].browse(vals['return_id'])
            if return_record and return_record.state in ['sent', 'in_progress', 'done']:
                raise UserError(_(
                    'Impossible d\'ajouter des lignes une fois le bon envoyé au fournisseur.\n'
                    'État actuel : %s'
                ) % dict(return_record._fields['state'].selection).get(return_record.state))
        
        if 'lot_id' in vals:
            lot = self.env['stock.lot'].browse(vals['lot_id'])
            if lot:
                self._auto_fill_from_lot(lot, vals)

        lines = super(ReturnSupplierLine, self).create(vals)

        # Log dans le chatter du bon de retour
        for line in lines:
            if line.return_id:
                body = _(
                    "Ligne ajoutée : produit <b>%s</b>, lot/série <b>%s</b>, emplacement <b>%s</b>."
                ) % (
                    line.product_id.display_name or '',
                    line.lot_id.name or '',
                    line.location_id.display_name or '',
                )
                line.return_id.message_post(body=body)

        return lines

    def write(self, vals):
        """Auto-remplit produit, emplacement et bon de commande depuis le lot lors de la mise à jour
        Bloque les modifications lorsque le bon de retour est envoyé ou au-delà (sauf champs autorisés)
        """
        # Sauvegarde des anciens types de retour pour log éventuel
        old_return_types = {}
        if 'return_type' in vals:
            for line in self:
                old_return_types[line.id] = line.return_type

        # Champs toujours autorisés à être modifiés (champs workflow/système)
        allowed_fields = {
            'state', 'return_type', 'vendor_bill_id', 'vendor_bill_line_id',
            'exchange_picking_id', 'exchange_receipt_id', 'refused_picking_id',
            'refused_receipt_id', 'stock_move_id', 'processed'
        }
        
        # Vérifie si la modification est autorisée
        for line in self:
            if line.return_id and line.return_id.state in ['sent', 'in_progress', 'done']:
                # Vérifie si un champ non autorisé est modifié
                modified_fields = set(vals.keys()) - allowed_fields
                if modified_fields:
                    raise UserError(_(
                        'Impossible de modifier les lignes une fois le bon envoyé au fournisseur.\n'
                        'Champs non modifiables : %s'
                    ) % ', '.join(modified_fields))
        
        if 'lot_id' in vals:
            lot = self.env['stock.lot'].browse(vals['lot_id'])
            if lot:
                self._auto_fill_from_lot(lot, vals)

        res = super(ReturnSupplierLine, self).write(vals)

        # Log du changement de type de retour dans le chatter du bon
        if 'return_type' in vals:
            for line in self:
                old_type = old_return_types.get(line.id)
                new_type = line.return_type
                if line.return_id and old_type and old_type != new_type:
                    body = _(
                        "Type de retour modifié pour le lot/série <b>%s</b> : <b>%s</b> → <b>%s</b>."
                    ) % (
                        line.lot_id.name or '',
                        dict(self._fields['return_type'].selection).get(old_type, old_type),
                        dict(self._fields['return_type'].selection).get(new_type, new_type),
                    )
                    line.return_id.message_post(body=body)

        return res

    def unlink(self):
        """Empêche la suppression lorsque le bon de retour est envoyé ou au-delà"""
        for line in self:
            if line.return_id and line.return_id.state in ['sent', 'in_progress', 'done']:
                raise UserError(_(
                    'Impossible de supprimer des lignes une fois le bon envoyé au fournisseur.\n'
                    'Bon : %s, État : %s'
                ) % (line.return_id.name, dict(line.return_id._fields['state'].selection).get(line.return_id.state)))
        return super(ReturnSupplierLine, self).unlink()
    
    @api.depends('attachment_ids')
    def _compute_attachment_count(self):
        """Calcule le nombre de pièces jointes"""
        for line in self:
            line.attachment_count = len(line.attachment_ids)

    @api.depends('return_type', 'vendor_bill_line_id', 'exchange_receipt_id', 'stock_move_id')
    def _compute_processed(self):
        """Calcule si la ligne est traitée basé sur le type de retour - OPTIMISÉ"""
        for line in self:
            if line.return_type == 'pending':
                line.processed = False
            elif line.return_type == 'refund':
                line.processed = bool(line.vendor_bill_line_id)
            elif line.return_type == 'exchange':
                # For exchange, "processed" means the receipt picking has been created (Fournisseur -> Stock).
                # We don't require additional pickings here; the physical validation can be done later.
                line.processed = bool(line.exchange_receipt_id)
            elif line.return_type == 'misuse':
                line.processed = bool(line.stock_move_id and line.stock_move_id.state == 'done')
            else:  # repair
                line.processed = False

    @api.depends('state')
    def _compute_return_type_readonly(self):
        """Calcule si return_type doit être en lecture seule.
        - Lecture seule TANT QUE la garantie/ligne n'est pas validée (state != 'validated')
        - Éditable UNIQUEMENT lorsque la ligne est validée (state == 'validated')
        """
        for line in self:
            # Le type de retour n'est modifiable que lorsque la ligne est validée
            line.return_type_readonly = (line.state != 'validated')

    @api.onchange('lot_id')
    def _onchange_lot_id(self):
        """Valide le lot et définit produit, emplacement et bon de commande
        Auto-remplit uniquement si le lot est valide : produit acheté auprès du même fournisseur, lot dans un emplacement interne de la société, etc.
        """
        if not self.lot_id or not self.return_id:
            return
        
        warning = {}
        
        # Automatically set product from lot
        if self.lot_id.product_id:
            self.product_id = self.lot_id.product_id
        
        # Find purchase order for this lot - optimized query (single search)
        # We need to check supplier match BEFORE auto-filling location
        move_line = self.env['stock.move.line'].search([
            ('lot_id', '=', self.lot_id.id),
            ('picking_id.picking_type_id.code', '=', 'incoming')
        ], order='date desc', limit=1)
        
        purchase_order = None
        if move_line and move_line.move_id.purchase_line_id:
            purchase_order = move_line.move_id.purchase_line_id.order_id
            self.purchase_order_line_id = move_line.move_id.purchase_line_id
            self.purchase_order_id = purchase_order
        
        # CRITICAL: Check supplier match BEFORE auto-filling location
        # Only auto-fill if product was purchased from the same supplier
        if self.return_id.partner_id:
            
            # If purchase order found, validate supplier match
            if purchase_order:
                if purchase_order.partner_id != self.return_id.partner_id:
                    # Save lot name before resetting
                    lot_name = self.lot_id.name if self.lot_id else ''
                    # Reset lot_id, product_id, and purchase order info since supplier doesn't match
                    warning = {
                        'title': _('Erreur'),
                        'message': _(
                            'Le produit avec le lot/série %s a été acheté auprès de %s, et non de %s. '
                            'Impossible d\'ajouter ce produit au retour. Veuillez sélectionner un lot/série acheté auprès du bon fournisseur.'
                        ) % (
                            lot_name,
                            purchase_order.partner_id.name,
                            self.return_id.partner_id.name
                        )
                    }
                    # Reset lot_id to prevent saving
                    return {'warning': warning, 'value': {'lot_id': False, 'product_id': False, 'purchase_order_id': False, 'purchase_order_line_id': False}}
            else:
                # No purchase order found - this might be a problem, but we'll let constraint handle it
                # However, we should still try to validate if possible
                pass
        
        # Get current location of the lot - optimized query
        # Only auto-fill if supplier check passed
        quant = self.env['stock.quant'].search([
            ('lot_id', '=', self.lot_id.id),
            ('quantity', '>', 0)
        ], limit=1, order='in_date desc')
        
        if quant:
            location = quant.location_id
            # Verify location is internal and belongs to the same company (valid for returns)
            if location.usage == 'internal' and location.company_id.id == self.return_id.company_id.id:
                self.location_id = location
            else:
                warning = {
                    'title': _('Avertissement'),
                    'message': _(
                        'Le produit se trouve dans l\'emplacement %s qui n\'est pas un emplacement interne de la compagnie %s. '
                        'Veuillez vérifier avant la validation.'
                    ) % (location.name, self.return_id.company_id.name)
                }
        else:
            # Try move lines if no quant
            move_line = self.env['stock.move.line'].search([
                ('lot_id', '=', self.lot_id.id)
            ], order='date desc', limit=1)
            if move_line and move_line.location_dest_id:
                location = move_line.location_dest_id
                # Verify location is internal and belongs to the same company
                if location.usage == 'internal' and location.company_id.id == self.return_id.company_id.id:
                    self.location_id = location
                else:
                    warning = {
                        'title': _('Avertissement'),
                        'message': _(
                            'Le produit se trouve dans l\'emplacement %s qui n\'est pas un emplacement interne de la compagnie %s. '
                            'Veuillez vérifier avant la validation.'
                        ) % (location.name, self.return_id.company_id.name)
                    }
            else:
                warning = {
                    'title': _('Avertissement'),
                    'message': _('Le numéro de lot/série %s n\'est pas en stock.') % self.lot_id.name
                }
        
        if warning:
            return {'warning': warning}
        
        return {}

    @api.onchange('product_id')
    def _onchange_product_id(self):
        """Réinitialise le lot lorsque le produit change"""
        if self.product_id:
            return {'domain': {'lot_id': [('product_id', '=', self.product_id.id)]}}

    @api.onchange('return_type')
    def _onchange_return_type(self):
        """Réinitialise les pickings d'échange lorsque le type de retour change"""
        if self.return_type and self.return_type != 'exchange':
            if self.exchange_picking_id or self.exchange_receipt_id:
                self.exchange_picking_id = False
                self.exchange_receipt_id = False
        return {'domain': {'lot_id': []}}

    @api.constrains('lot_id', 'product_id', 'location_id', 'return_id')
    def _check_validation_rules(self):
        """Valide que le lot est dans un emplacement interne de la société et acheté auprès du bon fournisseur - OPTIMISÉ
        Note : Lorsque le bon de retour est 'in_progress', les produits sont déjà à l'emplacement fournisseur, donc les vérifications d'emplacement sont ignorées.
        """
        for line in self:
            if not line.lot_id or not line.return_id or line.state == 'refused':
                continue
            
            # Ensure product is set from lot
            if not line.product_id and line.lot_id:
                raise ValidationError(_('Le produit doit être défini. Veuillez sélectionner un lot/série valide.'))
            
            # Skip location availability check if return is in_progress (products are already at vendor)
            # The vendor can validate warranty regardless of current product location
            if line.return_id.state != 'in_progress':
                # Check if lot is in stock - optimized query (only for draft/confirmed/sent states)
                quant = self.env['stock.quant'].search([
                    ('lot_id', '=', line.lot_id.id),
                    ('location_id', '=', line.location_id.id),
                    ('quantity', '>', 0)
                ], limit=1)
                
                if not quant:
                    raise ValidationError(_(
                        'Le numéro de lot/série %s n\'est pas disponible dans l\'emplacement %s.'
                    ) % (line.lot_id.name, line.location_id.name))
                
                # Check location is internal and belongs to the same company
                if line.location_id.usage != 'internal':
                    raise ValidationError(_(
                        'Le produit doit être dans un emplacement interne de la compagnie. '
                        'Emplacement actuel : %s (usage: %s)'
                    ) % (line.location_id.name, line.location_id.usage))
                
                if line.location_id.company_id.id != line.return_id.company_id.id:
                    raise ValidationError(_(
                        'L\'emplacement %s n\'appartient pas à la même compagnie que le bon de retour (%s). '
                        'Emplacement compagnie : %s'
                    ) % (
                        line.location_id.name,
                        line.return_id.company_id.name,
                        line.location_id.company_id.name or _('Aucune')
                    ))
            
            # Check supplier match (always check, regardless of state)
            if line.return_id.partner_id:
                # Find purchase order for this lot if not already set
                purchase_order = line.purchase_order_id
                if not purchase_order and line.lot_id:
                    # Try to find purchase order from incoming move lines
                    move_line = self.env['stock.move.line'].search([
                        ('lot_id', '=', line.lot_id.id),
                        ('picking_id.picking_type_id.code', '=', 'incoming')
                    ], order='date desc', limit=1)
                    if move_line and move_line.move_id.purchase_line_id:
                        purchase_order = move_line.move_id.purchase_line_id.order_id
                
                # Validate supplier match if purchase order found
                if purchase_order:
                    if purchase_order.partner_id != line.return_id.partner_id:
                        raise ValidationError(_(
                            'Le produit avec le lot/série %s a été acheté auprès de %s, et non de %s. '
                            'Impossible d\'ajouter ce produit au retour.'
                        ) % (
                            line.lot_id.name,
                            purchase_order.partner_id.name,
                            line.return_id.partner_id.name
                        ))
                else:
                    # No purchase order found - this might indicate the lot was not purchased
                    # or was created manually. We should still allow it but log a warning.
                    # For now, we'll allow it but could add a stricter check if needed.
                    pass

    def action_validate(self):
        """Valide la ligne - Approbation fournisseur du retour à la société"""
        self.ensure_one()
        
        if self.return_id.state != 'in_progress':
            raise UserError(_('Le bon doit être envoyé au fournisseur (état: En cours) avant de valider les lignes. Le fournisseur doit d\'abord recevoir et examiner le produit.'))
        
        if not self.lot_id:
            raise UserError(_('Veuillez sélectionner un numéro de lot/série.'))
        
        # Ensure product is set
        if not self.product_id and self.lot_id:
            self.product_id = self.lot_id.product_id
        
        if not self.product_id:
            raise UserError(_('Le produit n\'a pas pu être déterminé depuis le lot/série. Veuillez vérifier le lot/série sélectionné.'))
        
        # Trigger constraint validation
        self._check_validation_rules()
        
        # Set state to validated - this represents supplier approval
        self.write({'state': 'validated'})
        
        # Force recompute by accessing the field (triggers @api.depends)
        _ = self.return_type_readonly
        
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def action_refuse(self):
        """Refuse la ligne (la réception depuis le fournisseur est maintenant gérée manuellement)"""
        self.ensure_one()
        
        if self.return_id.state != 'in_progress':
            raise UserError(_('Le bon doit être en cours (état: En cours) avant de refuser les lignes.'))
        
        # Set state to refused only - no automatic reception picking
        self.write({'state': 'refused'})
        
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
    
    def _create_refused_receipt(self):
        """Crée un bon de réception pour une ligne refusée - le produit revient du fournisseur vers le stock"""
        self.ensure_one()
        
        if not self.product_id or not self.lot_id:
            raise UserError(_('Le produit et le lot/série doivent être définis pour créer le bon de réception.'))
        
        # Find incoming picking type for transfer from supplier to stock
        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'incoming'),
            ('warehouse_id.company_id', '=', self.return_id.company_id.id)
        ], limit=1)
        
        if not picking_type:
            picking_type = self.env['stock.picking.type'].search([
                ('code', '=', 'incoming'),
                ('company_id', '=', self.return_id.company_id.id)
            ], limit=1)
        
        if not picking_type:
            raise UserError(_('Aucun type de prélèvement entrant trouvé. Veuillez configurer les paramètres de l\'entrepôt.'))
        
        # Get supplier location
        supplier_location = self.env['stock.location'].search([
            ('usage', '=', 'supplier'),
            ('company_id', '=', self.return_id.company_id.id)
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
                ('company_id', '=', self.return_id.company_id.id)
            ], limit=1)
        
        if not dest_location:
            raise UserError(_('Aucun emplacement de destination configuré pour le type de prélèvement entrant.'))
        
        # Create bon de réception for refused product
        receipt_picking_vals = {
            'partner_id': self.return_id.partner_id.id,
            'picking_type_id': picking_type.id,
            'location_id': supplier_location.id,
            'location_dest_id': dest_location.id,
            'origin': _('Réception refusée depuis retour : %s') % self.return_id.name,
            'company_id': self.return_id.company_id.id,
            'note': _('Bon de Réception - Produit refusé : %s - Lot/Série : %s') % (self.product_id.name, self.lot_id.name),
        }
        
        receipt_picking = self.env['stock.picking'].create(receipt_picking_vals)
        
        # Create move
        move_vals = {
            'name': _('Réception Refusée : %s') % self.product_id.name,
            'product_id': self.product_id.id,
            'product_uom_qty': 1.0,
            'product_uom': self.product_id.uom_id.id,
            'picking_id': receipt_picking.id,
            'location_id': supplier_location.id,
            'location_dest_id': dest_location.id,
            'origin': _('Réception refusée depuis retour : %s') % self.return_id.name,
            'company_id': self.return_id.company_id.id,
        }
        
        move = self.env['stock.move'].create(move_vals)
        
        # Create move line
        move_line_vals = {
            'move_id': move.id,
            'product_id': self.product_id.id,
            'product_uom_id': self.product_id.uom_id.id,
            'location_id': supplier_location.id,
            'location_dest_id': dest_location.id,
            'lot_id': self.lot_id.id,
            'qty_done': 1.0,
            'picking_id': receipt_picking.id,
        }
        
        self.env['stock.move.line'].create(move_line_vals)
        
        # Link receipt picking to line
        self.refused_receipt_id = receipt_picking.id
        
        return receipt_picking

    def action_reset_to_pending(self):
        """Réinitialise à en attente"""
        self.ensure_one()
        self.write({'state': 'pending'})
        return True
