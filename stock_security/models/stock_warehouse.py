# -*- coding: utf-8 -*-

from odoo import models, fields, api


class StockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    stock_security_replenishment_mode = fields.Selection(
        [
            ('block', 'Blocage Total'),
            ('limit', 'Limitation selon Stock Libre'),
        ],
        string='Mode de Réassort avec Stock Sécurité',
        default='limit',
        help='Blocage Total : Aucun réassort vers les magasins si le stock libre du dépôt est <= 0.\n'
             'Limitation : Les réassorts sont limités au stock libre disponible (recommandé).'
    )
