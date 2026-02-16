# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
import logging

_logger = logging.getLogger(__name__)


class StockWarehouseOrderpoint(models.Model):
    _inherit = 'stock.warehouse.orderpoint'

    stock_security_qty = fields.Float(
        string='Stock Sécurité',
        default=0.0,
        help='Quantité de stock sécurité à conserver dans cet emplacement. '
             'Les réassorts vers les magasins seront bloqués ou limités si le stock libre '
             '(stock disponible - stock sécurité) du dépôt source est insuffisant.'
    )
    
    def write(self, vals):
        """
        Surcharge pour logger toute modification du stock_security_qty
        """
        if 'stock_security_qty' in vals:
            for record in self:
                old_value = record.stock_security_qty
                new_value = vals['stock_security_qty']
                if old_value != new_value:
                    _logger.warning(
                        "REAS-SEC: Modification du stock sécurité pour %s (Location: %s) - %.2f → %.2f",
                        record.product_id.name if record.product_id else 'N/A',
                        record.location_id.name if record.location_id else 'N/A',
                        old_value, new_value
                    )
        return super(StockWarehouseOrderpoint, self).write(vals)

    def _get_replenishment_mode(self, source_warehouse=None):
        """
        Récupère le mode de réassort depuis l'entrepôt source
        
        :param source_warehouse: stock.warehouse - Entrepôt source (dépôt)
        :return: 'block' ou 'limit'
        """
        if source_warehouse and source_warehouse.stock_security_replenishment_mode:
            return source_warehouse.stock_security_replenishment_mode
        
        # Fallback par défaut : Limitation selon Stock Libre
        return 'limit'

    def _get_source_location_stock_security(self, product_id, location_id):
        """
        Récupère le stock sécurité depuis l'orderpoint du dépôt source
        
        :param product_id: Produit concerné
        :param location_id: Emplacement source (dépôt)
        :return: Quantité de stock sécurité
        """
        if not location_id or not product_id:
            _logger.debug(
                "REAS-SEC: _get_source_location_stock_security appelé avec location_id=%s, product_id=%s",
                location_id, product_id
            )
            return 0.0
        
        # Chercher l'orderpoint du dépôt pour ce produit (optimisé avec limit)
        source_orderpoint = self.env['stock.warehouse.orderpoint'].search([
            ('product_id', '=', product_id.id),
            ('location_id', '=', location_id.id),
            ('stock_security_qty', '>', 0),
        ], limit=1, order='stock_security_qty desc')
        
        if source_orderpoint:
            _logger.debug(
                "REAS-SEC: Stock sécurité trouvé pour %s (Location: %s) - %.2f",
                product_id.name, location_id.name, source_orderpoint.stock_security_qty
            )
            return source_orderpoint.stock_security_qty
        
        _logger.debug(
            "REAS-SEC: Aucun stock sécurité défini pour %s (Location: %s)",
            product_id.name, location_id.name
        )
        return 0.0

    def _get_available_stock_free(self, product_id, location_id, exclude_orderpoint=None):
        """
        Calcule le stock libre RÉEL (disponible - sécurité - réassorts planifiés) d'un emplacement
        
        :param product_id: Produit concerné
        :param location_id: Emplacement à vérifier
        :param exclude_orderpoint: Orderpoint à exclure du calcul (celui en cours de traitement)
        :return: Stock libre réel (float)
        """
        if not location_id or not product_id:
            _logger.warning(
                "REAS-SEC: _get_available_stock_free appelé avec location_id=%s, product_id=%s",
                location_id, product_id
            )
            return 0.0
        
        # Stock RÉEL disponible - Calculer via les quants pour être sûr
        # free_qty peut être 0 si le contexte n'est pas correct
        quants = self.env['stock.quant']._gather(product_id, location_id)
        stock_real = sum(quants.mapped('quantity')) - sum(quants.mapped('reserved_quantity'))
        
        # Vérifier aussi avec free_qty pour comparaison
        try:
            free_qty_value = product_id.with_context(location=location_id.id).free_qty
            if abs(stock_real - free_qty_value) > 0.01:  # Si différence significative
                _logger.warning(
                    "REAS-SEC: Différence entre calcul quants (%.2f) et free_qty (%.2f) pour %s (Location: %s)",
                    stock_real, free_qty_value, product_id.name, location_id.name
                )
        except (AttributeError, Exception) as e:
            _logger.debug(
                "REAS-SEC: Impossible d'obtenir free_qty pour %s (Location: %s): %s",
                product_id.name, location_id.name, str(e)
            )
        
        # Stock sécurité du dépôt
        security_qty = self._get_source_location_stock_security(product_id, location_id)
        
        # Si pas de stock sécurité défini, on ne bloque rien (comportement par défaut)
        if security_qty == 0:
            _logger.info(
                "REAS-SEC: Pas de stock sécurité défini pour %s (Dépôt: %s) - Stock libre = Stock réel: %.2f",
                product_id.name, location_id.name, stock_real
            )
            return max(0.0, stock_real)  # Retourner le stock réel sans restriction
        
        # Calculer les réassorts déjà planifiés/en cours depuis ce dépôt
        # (mouvements sortants depuis location_id vers d'autres emplacements)
        outgoing_moves_qty = self._get_planned_replenishments_qty(product_id, location_id, exclude_orderpoint)
        
        # Stock libre = stock réel - sécurité - réassorts déjà planifiés
        stock_free = stock_real - security_qty - outgoing_moves_qty
        
        # Log détaillé
        _logger.info(
            "REAS-SEC: Stock libre calculé pour %s (Dépôt: %s) - Réel: %.2f, Sécurité: %.2f, Réassorts planifiés: %.2f → Libre: %.2f",
            product_id.name, location_id.name, stock_real, security_qty, outgoing_moves_qty, stock_free
        )
        
        return max(0.0, stock_free)  # Ne pas retourner de valeur négative

    def _get_planned_replenishments_qty(self, product_id, location_id, exclude_orderpoint=None):
        """
        Calcule la quantité totale des réassorts déjà planifiés/en cours depuis le dépôt
        
        IMPORTANT: On ne compte PAS les qty_to_order des autres orderpoints car ils sont
        calculés en parallèle. On compte uniquement les mouvements STOCK.MOVE déjà créés.
        
        :param product_id: Produit concerné
        :param location_id: Emplacement source (dépôt)
        :param exclude_orderpoint: Orderpoint à exclure du calcul (non utilisé ici mais pour cohérence)
        :return: Quantité totale des réassorts planifiés (via stock.move)
        """
        if not location_id or not product_id:
            return 0.0
        
        # Compter uniquement les mouvements sortants DÉJÀ CRÉÉS (stock.move)
        # Ces mouvements représentent les réassorts déjà planifiés/en cours
        # IMPORTANT: Exclure les mouvements internes au dépôt (même entrepôt)
        source_warehouse = location_id.warehouse_id
        outgoing_moves = self.env['stock.move'].search([
            ('product_id', '=', product_id.id),
            ('location_id', '=', location_id.id),
            ('location_dest_id.usage', '=', 'internal'),  # Vers un autre emplacement interne
            ('state', 'in', ['draft', 'waiting', 'assigned', 'partially_available']),
        ])
        
        # Filtrer pour exclure les mouvements internes au même entrepôt (ex: Input -> Quality Control)
        # On garde uniquement les mouvements vers d'autres entrepôts (réassorts magasins)
        if source_warehouse:
            outgoing_moves = outgoing_moves.filtered(
                lambda m: m.location_dest_id.warehouse_id and m.location_dest_id.warehouse_id != source_warehouse
            )
        
        total_planned = 0.0
        for move in outgoing_moves:
            # Quantité restante à livrer (quantité totale - quantité déjà livrée)
            remaining_qty = move.product_uom_qty - move.quantity_done
            total_planned += remaining_qty
            _logger.debug(
                "REAS-SEC: Mouvement planifié trouvé pour %s - %s → %s: %.2f (État: %s)",
                product_id.name, move.location_id.name, move.location_dest_id.name,
                remaining_qty, move.state
            )
        
        if total_planned > 0:
            _logger.info(
                "REAS-SEC: Total réassorts planifiés pour %s depuis %s: %.2f",
                product_id.name, location_id.name, total_planned
            )
        
        return total_planned

    def _get_source_location_for_replenishment(self):
        """
        Identifie l'emplacement source (dépôt) et l'entrepôt source pour le réassort
        
        :return: tuple (stock.location, stock.warehouse) ou (False, False)
        """
        self.ensure_one()
        
        # Si l'orderpoint a un entrepôt avec un resupply warehouse
        if self.warehouse_id and self.warehouse_id.resupply_wh_ids:
            # Prendre le premier entrepôt resupply (généralement le dépôt principal)
            resupply_wh = self.warehouse_id.resupply_wh_ids[0]
            return resupply_wh.lot_stock_id, resupply_wh
        
        # Sinon, chercher via les routes de réassort
        # Utiliser les routes du produit ou de l'emplacement
        routes = self.product_id.route_ids
        if not routes and self.location_id.warehouse_id:
            routes = self.location_id.warehouse_id.route_ids
        
        # Filtrer les routes de réassort (exclure MTO)
        replenish_routes = routes.filtered(
            lambda r: r.id != self.env.ref('stock.route_warehouse0_mto', raise_if_not_found=False).id
        )
        
        if replenish_routes:
            # Chercher l'emplacement source dans les règles de stock (pull)
            rule = self.env['stock.rule'].search([
                ('route_id', 'in', replenish_routes.ids),
                ('action', '=', 'pull'),
                ('location_src_id', '!=', False),
            ], limit=1, order='sequence')
            
            if rule and rule.location_src_id:
                source_location = rule.location_src_id
                source_warehouse = source_location.warehouse_id
                return source_location, source_warehouse
        
        return False, False

    @api.depends('stock_security_qty', 'qty_multiple', 'product_min_qty', 'product_max_qty', 'visibility_days', 'product_id', 'location_id')
    def _compute_qty_to_order(self):
        """
        Surcharge du calcul natif d'Odoo pour intégrer le Stock Sécurité.
        
        IMPORTANT: Cette méthode ne modifie PAS qty_to_order.
        Elle laisse Odoo calculer normalement (logique Min/Max standard).
        Le blocage/limitation se fait uniquement dans action_replenish() quand on clique sur "Order Now".
        
        Cela permet d'afficher toujours la valeur calculée par Odoo dans le champ qty_to_order,
        même si le stock sécurité bloque le réassort.
        """
        # Laisser Odoo calculer normalement - on ne modifie rien ici
        super(StockWarehouseOrderpoint, self)._compute_qty_to_order()
        
        # Log pour debug : voir ce qu'Odoo a calculé
        for op in self:
            if op.stock_security_qty == 0:  # Magasins uniquement
                _logger.debug(
                    "REAS-SEC: Calcul Odoo pour %s (Magasin: %s) - qty_to_order: %.2f, On Hand: %.2f, Forecast: %.2f, Min: %.2f, Max: %.2f",
                    op.product_id.name, op.location_id.name, op.qty_to_order, 
                    op.qty_on_hand, op.qty_forecast, op.product_min_qty, op.product_max_qty
                )

    def _procure_orderpoint_confirm(self, use_new_cursor=False, company_id=None, raise_user_error=True):
        """
        Surcharge de _procure_orderpoint_confirm pour appliquer la logique de stock sécurité
        en mode automatique (scheduler).
        
        IMPORTANT: Cette méthode est appelée par le scheduler automatique pour les orderpoints
        avec trigger "Auto". Elle doit vérifier le stock libre AVANT de créer les procurements.
        """
        # 1. Forcer le recalcul de qty_to_order AVANT le traitement
        self._compute_qty_to_order()
        
        # 2. Filtrer uniquement les orderpoints avec qty_to_order > 0
        orderpoints_filtered = self.filtered(lambda op: op.qty_to_order > 0)
        
        if not orderpoints_filtered:
            # Aucun orderpoint ne peut être réassorti
            return {}
        
        # 3. VÉRIFICATION DU STOCK LIBRE : Appliquer la logique de stock sécurité
        orderpoints_validated = self.env['stock.warehouse.orderpoint']
        qty_original_dict = {}  # Pour restaurer après
        
        for op in orderpoints_filtered:
            # Sauvegarder la quantité originale
            qty_original_dict[op.id] = op.qty_to_order
            
            # IMPORTANT: Pour les orderpoints du dépôt (avec stock_security_qty > 0),
            # on laisse passer SANS vérification car ils n'ont pas de source_location interne
            # (ils peuvent avoir une route "Buy" qui va vers un fournisseur, ou route "Manufacture")
            if op.stock_security_qty > 0:
                # C'est le dépôt lui-même, on laisse passer sans restriction
                _logger.debug(
                    "REAS-SEC (Auto): Orderpoint dépôt détecté pour %s (Location: %s) - Laisser passer sans restriction",
                    op.product_id.name, op.location_id.name
                )
                orderpoints_validated |= op
                continue
            
            # C'est un magasin, vérifier le stock libre du dépôt source
            source_location, source_warehouse = op._get_source_location_for_replenishment()
            if source_location and source_location.usage == 'internal':
                stock_free = op._get_available_stock_free(op.product_id, source_location)
                mode = op._get_replenishment_mode(source_warehouse=source_warehouse)
                
                if mode == 'block':
                    # Mode Blocage : Si le stock libre ne suffit pas, on bloque
                    if stock_free <= 0 or stock_free < op.qty_to_order:
                        _logger.warning(
                            "REAS-SEC (Auto): Blocage pour %s (Magasin: %s) - Besoin: %.2f, Stock libre: %.2f",
                            op.product_id.name, op.location_id.name, op.qty_to_order, stock_free
                        )
                        continue
                
                elif mode == 'limit':
                    # Mode Limitation : Si le stock libre est insuffisant, on limite
                    if stock_free <= 0:
                        _logger.warning(
                            "REAS-SEC (Auto): Blocage pour %s (Magasin: %s) - Stock libre: %.2f",
                            op.product_id.name, op.location_id.name, stock_free
                        )
                        continue
                    elif stock_free < op.qty_to_order:
                        # On limite : modifier temporairement qty_to_order pour la création
                        _logger.info(
                            "REAS-SEC (Auto): Limitation pour %s (Magasin: %s) - Besoin: %.2f, Stock libre: %.2f → Création avec %.2f",
                            op.product_id.name, op.location_id.name, op.qty_to_order, stock_free, stock_free
                        )
                        # Modifier temporairement qty_to_order pour limiter la création
                        op.qty_to_order = stock_free
                        orderpoints_validated |= op
                        continue
            
            # Pas de restriction ou stock libre suffisant, on valide
            orderpoints_validated |= op
        
        # 4. Si aucun orderpoint n'est validé, retourner vide
        if not orderpoints_validated:
            _logger.info("REAS-SEC (Auto): Aucun réassort créé - Stock libre insuffisant")
            return {}
        
        # 5. Appeler la méthode parente avec les orderpoints validés
        try:
            result = super(StockWarehouseOrderpoint, orderpoints_validated)._procure_orderpoint_confirm(
                use_new_cursor=use_new_cursor,
                company_id=company_id,
                raise_user_error=raise_user_error
            )
            
            # 6. RESTAURER les quantités originales dans qty_to_order
            # pour que l'affichage reste correct (valeur Odoo, pas limitée)
            for op_id, qty_original in qty_original_dict.items():
                if op_id in orderpoints_validated.ids:
                    op_to_restore = self.browse(op_id)
                    # Restaurer la valeur originale
                    op_to_restore.qty_to_order = qty_original
                    _logger.debug(
                        "REAS-SEC (Auto): Quantité restaurée pour %s (Magasin: %s) - %.2f",
                        op_to_restore.product_id.name, op_to_restore.location_id.name, qty_original
                    )
            
            # 7. Forcer le recalcul APRÈS la création des procurements
            if orderpoints_validated.ids:
                self.browse(orderpoints_validated.ids).invalidate_recordset(['qty_to_order'])
                orderpoints_after = self.browse(orderpoints_validated.ids)
                orderpoints_after._compute_qty_to_order()
                orderpoints_after.invalidate_recordset(['qty_to_order'])
                
                _logger.info(
                    "REAS-SEC (Auto): Recalcul effectué après réassort pour %s orderpoints",
                    len(orderpoints_after)
                )
            
            return result
        except Exception as e:
            # En cas d'erreur, restaurer quand même les quantités
            for op_id, qty_original in qty_original_dict.items():
                if op_id in orderpoints_validated.ids:
                    self.browse(op_id).qty_to_order = qty_original
            
            _logger.error(
                "REAS-SEC (Auto): Erreur lors du réassort pour %s: %s",
                orderpoints_validated.mapped('product_id.name'), str(e)
            )
            raise

    def action_replenish(self):
        """
        Surcharge de l'action de réassort pour appliquer la logique de stock sécurité
        
        IMPORTANT: Cette méthode est appelée quand on clique sur "Order Once" dans la vue.
        Elle doit vérifier le stock libre AVANT de créer les transferts.
        """
        # 1. Forcer le recalcul de qty_to_order AVANT l'action
        # Cela appliquera notre logique de stock sécurité
        self._compute_qty_to_order()
        
        # 2. Filtrer uniquement les orderpoints avec qty_to_order > 0
        # (ceux qui ont passé la vérification du stock sécurité)
        orderpoints_filtered = self.filtered(lambda op: op.qty_to_order > 0)
        
        if not orderpoints_filtered:
            # Aucun orderpoint ne peut être réassorti (stock sécurité insuffisant)
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Réassort'),
                    'message': _('Aucun réassort créé. Le stock libre du dépôt est insuffisant pour respecter la sécurité.'),
                    'type': 'warning',
                    'sticky': False,
                }
            }
        
        # 3. VÉRIFICATION DU STOCK LIBRE : Vérifier le stock libre pour chaque orderpoint
        # IMPORTANT: On stocke les quantités originales et on modifie temporairement qty_to_order
        # pour limiter la création, puis on restaure après
        orderpoints_validated = self.env['stock.warehouse.orderpoint']
        blocked_orderpoints = []
        qty_original_dict = {}  # Pour restaurer après
        
        for op in orderpoints_filtered:
            # Sauvegarder la quantité originale
            qty_original_dict[op.id] = op.qty_to_order
            
            # IMPORTANT: Pour les orderpoints du dépôt (avec stock_security_qty > 0),
            # on laisse passer SANS vérification car ils n'ont pas de source_location interne
            # (ils peuvent avoir une route "Buy" qui va vers un fournisseur, ou route "Manufacture")
            if op.stock_security_qty > 0:
                # C'est le dépôt lui-même, on laisse passer sans restriction
                _logger.debug(
                    "REAS-SEC: Orderpoint dépôt détecté pour %s (Location: %s) - Laisser passer sans restriction",
                    op.product_id.name, op.location_id.name
                )
                orderpoints_validated |= op
                continue
            
            # C'est un magasin, vérifier le stock libre du dépôt source
            source_location, source_warehouse = op._get_source_location_for_replenishment()
            _logger.info(
                "REAS-SEC (Manual): Vérification pour %s (Magasin: %s) - Source location: %s, Source warehouse: %s",
                op.product_id.name, op.location_id.name,
                source_location.name if source_location else 'None',
                source_warehouse.name if source_warehouse else 'None'
            )
            if source_location and source_location.usage == 'internal':
                stock_free = op._get_available_stock_free(op.product_id, source_location)
                mode = op._get_replenishment_mode(source_warehouse=source_warehouse)
                _logger.info(
                    "REAS-SEC (Manual): Stock libre calculé pour %s (Magasin: %s) depuis %s - Stock libre: %.2f, Mode: %s, Besoin: %.2f",
                    op.product_id.name, op.location_id.name, source_location.name, stock_free, mode, op.qty_to_order
                )
                
                if mode == 'block':
                    # Mode Blocage : Si le stock libre ne suffit pas, on bloque
                    if stock_free <= 0 or stock_free < op.qty_to_order:
                        blocked_orderpoints.append({
                            'name': op.product_id.name,
                            'location': op.location_id.name,
                            'qty': op.qty_to_order,
                            'stock_free': stock_free
                        })
                        _logger.warning(
                            "REAS-SEC: Blocage pour %s (Magasin: %s) - Besoin: %.2f, Stock libre: %.2f",
                            op.product_id.name, op.location_id.name, op.qty_to_order, stock_free
                        )
                        continue
                
                elif mode == 'limit':
                    # Mode Limitation : Si le stock libre est insuffisant, on limite
                    if stock_free <= 0:
                        blocked_orderpoints.append({
                            'name': op.product_id.name,
                            'location': op.location_id.name,
                            'qty': op.qty_to_order,
                            'stock_free': stock_free
                        })
                        _logger.warning(
                            "REAS-SEC: Blocage pour %s (Magasin: %s) - Stock libre: %.2f",
                            op.product_id.name, op.location_id.name, stock_free
                        )
                        continue
                    elif stock_free < op.qty_to_order:
                        # On limite : modifier temporairement qty_to_order pour la création
                        _logger.info(
                            "REAS-SEC: Limitation pour %s (Magasin: %s) - Besoin: %.2f, Stock libre: %.2f → Création avec %.2f",
                            op.product_id.name, op.location_id.name, op.qty_to_order, stock_free, stock_free
                        )
                        # Modifier temporairement qty_to_order pour limiter la création
                        op.qty_to_order = stock_free
                        orderpoints_validated |= op
                        continue
            
            # Pas de restriction ou stock libre suffisant, on valide
            orderpoints_validated |= op
        
        # 4. Si tous les orderpoints sont bloqués, afficher un warning
        if not orderpoints_validated and blocked_orderpoints:
            message = _('Aucun réassort créé. Le stock libre du dépôt est insuffisant pour respecter la sécurité.\n\n')
            for blocked in blocked_orderpoints:
                message += _('- %s (Magasin: %s) : Besoin %.2f, Stock libre %.2f\n') % (
                    blocked['name'], blocked['location'], blocked['qty'], blocked['stock_free']
                )
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Réassort'),
                    'message': message,
                    'type': 'warning',
                    'sticky': False,
                }
            }
        
        # 5. Si aucun orderpoint n'a de besoin, afficher un message info
        if not orderpoints_validated:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Réassort'),
                    'message': _('Aucun réassort à créer.'),
                    'type': 'info',
                    'sticky': False,
                }
            }
        
        # 6. Stocker les IDs originaux pour forcer le recalcul après
        original_orderpoint_ids = orderpoints_filtered.ids
        
        # 7. Log avant l'action
        for op in orderpoints_validated:
            qty_to_use = op.env.context.get('limit_qty_to_stock_free', op.qty_to_order)
            route_info = ', '.join(op.product_id.route_ids.mapped('name')) if op.product_id.route_ids else 'N/A'
            _logger.info(
                "REAS-SEC: Réassort validé pour %s (Location: %s, Route: %s) - Quantité: %.2f",
                op.product_id.name, op.location_id.name, route_info, op.qty_to_order
            )
        
        # 8. Appeler la méthode parente pour créer les transferts/procurements
        # Les quantités limitées sont déjà dans qty_to_order (modifiées temporairement)
        # Pour les orderpoints avec route "Buy", cela créera des procurements qui généreront des bons de commande
        try:
            _logger.info(
                "REAS-SEC: Appel de super().action_replenish() pour %s orderpoints",
                len(orderpoints_validated)
            )
            result = super(StockWarehouseOrderpoint, orderpoints_validated).action_replenish()
            _logger.info(
                "REAS-SEC: super().action_replenish() terminé - Résultat: %s",
                result if result else 'Aucun résultat retourné'
            )
            
            # 9. RESTAURER les quantités originales dans qty_to_order
            # pour que l'affichage reste correct (valeur Odoo, pas limitée)
            # IMPORTANT: On restaure uniquement si la quantité a été modifiée (limitation)
            for op_id, qty_original in qty_original_dict.items():
                if op_id in [op.id for op in orderpoints_validated]:
                    op_to_restore = self.browse(op_id)
                    # Restaurer uniquement si la quantité actuelle est différente de l'originale
                    # (cela signifie qu'elle a été limitée)
                    if op_to_restore.qty_to_order != qty_original:
                        op_to_restore.qty_to_order = qty_original
                        _logger.debug(
                            "REAS-SEC: Quantité restaurée pour %s (Location: %s) - %.2f → %.2f",
                            op_to_restore.product_id.name, op_to_restore.location_id.name,
                            op_to_restore.qty_to_order, qty_original
                        )
                    else:
                        _logger.debug(
                            "REAS-SEC: Pas de restauration nécessaire pour %s (Location: %s) - Quantité inchangée: %.2f",
                            op_to_restore.product_id.name, op_to_restore.location_id.name, qty_original
                        )
            
            # 10. Forcer le recalcul APRÈS la création du transfert
            # pour que qty_to_order soit mis à jour avec la valeur Odoo (qui prendra en compte les transferts créés)
            if original_orderpoint_ids:
                self.browse(original_orderpoint_ids).invalidate_recordset(['qty_to_order'])
                orderpoints_after = self.browse(original_orderpoint_ids)
                orderpoints_after._compute_qty_to_order()
                orderpoints_after.invalidate_recordset(['qty_to_order'])
                
                _logger.info(
                    "REAS-SEC: Recalcul effectué après réassort pour %s orderpoints",
                    len(orderpoints_after)
                )
            
            return result
        except Exception as e:
            # En cas d'erreur, restaurer quand même les quantités
            for op_id, qty_original in qty_original_dict.items():
                if op_id in [op.id for op in orderpoints_validated]:
                    self.browse(op_id).qty_to_order = qty_original
            
            _logger.error(
                "REAS-SEC: Erreur lors du réassort pour %s: %s",
                orderpoints_validated.mapped('product_id.name'), str(e)
            )
            raise
