# -*- coding: utf-8 -*-

from odoo import models, fields, api


class ReturnSupplierConfig(models.TransientModel):
    _name = 'return.supplier.config'
    _description = 'Configuration Retour Fournisseur'

    route_mode = fields.Selection(
        [
            ('direct', 'Envoyer directement depuis chaque SAV'),
            ('central', 'Regrouper vers un SAV central puis envoyer au fournisseur'),
        ],
        string='Mode de routage',
        default='direct',
        required=True,
        help="Définit comment les produits quittent les emplacements SAV pour aller chez le fournisseur."
    )
    central_sav_location_id = fields.Many2one(
        'stock.location',
        string='SAV central',
        domain="[('usage', '=', 'internal')]",
        help="Si défini avec le mode de routage 'Regrouper vers un SAV central', tous les produits seront "
             "d'abord transférés depuis leurs emplacements SAV vers cet emplacement avant l'envoi au fournisseur."
    )
    supplier_picking_type_id = fields.Many2one(
        'stock.picking.type',
        string="Type d'opération fournisseur",
        domain="[('code', '=', 'outgoing')]",
        help="Type d'opération (bon de livraison) utilisé pour envoyer les produits au fournisseur."
    )

    @api.model
    def default_get(self, fields_list):
        """Charge les valeurs de configuration sauvegardées lors de l'ouverture de l'assistant"""
        res = super(ReturnSupplierConfig, self).default_get(fields_list)
        ICP = self.env['ir.config_parameter'].sudo()
        
        route_mode = ICP.get_param('return_to_supplier.route_mode', 'direct')
        central_sav_location_id = ICP.get_param('return_to_supplier.central_sav_location_id', False)
        supplier_picking_type_id = ICP.get_param('return_to_supplier.supplier_picking_type_id', False)
        
        res.update({
            'route_mode': route_mode if route_mode else 'direct',
            'central_sav_location_id': int(central_sav_location_id) if central_sav_location_id and central_sav_location_id != 'False' else False,
            'supplier_picking_type_id': int(supplier_picking_type_id) if supplier_picking_type_id and supplier_picking_type_id != 'False' else False,
        })
        return res

    def action_apply(self):
        """Sauvegarde les valeurs de configuration dans ir.config_parameter"""
        self.ensure_one()
        ICP = self.env['ir.config_parameter'].sudo()
        
        ICP.set_param('return_to_supplier.route_mode', self.route_mode or 'direct')
        ICP.set_param('return_to_supplier.central_sav_location_id', self.central_sav_location_id.id if self.central_sav_location_id else False)
        ICP.set_param('return_to_supplier.supplier_picking_type_id', self.supplier_picking_type_id.id if self.supplier_picking_type_id else False)
        
        return {'type': 'ir.actions.act_window_close'}
