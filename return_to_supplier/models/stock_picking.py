# -*- coding: utf-8 -*-

from odoo import models, api


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def button_validate(self):
        """Surcharge pour mettre à jour le statut du bon de retour lorsque les pickings de livraison sont validés"""
        res = super(StockPicking, self).button_validate()
        
        # Check if this picking is linked to a return order
        self._update_return_supplier_status()
        
        return res

    def _action_done(self):
        """Surcharge pour mettre à jour le statut du bon de retour lorsque les pickings sont terminés"""
        res = super(StockPicking, self)._action_done()
        
        # Check if this picking is linked to a return order
        self._update_return_supplier_status()
        
        return res

    def _update_return_supplier_status(self):
        """Met à jour le statut du bon de retour à 'in_progress' lorsque tous les pickings de livraison sont validés"""
        ReturnSupplier = self.env['return.supplier']
        
        for picking in self:
            if picking.state != 'done':
                continue
            
            # Find return orders that have this picking in their transfer_picking_ids
            return_orders = ReturnSupplier.search([
                ('transfer_picking_ids', 'in', picking.id),
                ('state', '=', 'sent')
            ])
            
            for return_order in return_orders:
                # Check if ALL delivery pickings are done (both step 1 and step 2)
                all_pickings = return_order.transfer_picking_ids
                if all_pickings and all(p.state == 'done' for p in all_pickings):
                    # All pickings validated - move to in_progress
                    return_order.with_context(skip_readonly_check=True).write({'state': 'in_progress'})
