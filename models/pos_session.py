 # -*- coding: utf-8 -*-
from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)

class PosSession(models.Model):
    _inherit = "pos.session"

    def _loader_params_product_product(self):
        """Add sh_brand_id and standard_price to product fields loaded in POS"""
        params = super()._loader_params_product_product()
        params.setdefault('search_params', {}).setdefault('fields', [])
        
        fields_to_add = ['sh_brand_id', 'standard_price']
        for field in fields_to_add:
            if field not in params['search_params']['fields']:
                params['search_params']['fields'].append(field)
        
        _logger.debug('[PRICELIST LOADER] Product fields: %s', params['search_params']['fields'])
        return params

    def _product_pricelist_item_fields(self):
        """Add custom fields to pricelist items"""
        fields = super()._product_pricelist_item_fields()
        custom_fields = ['sh_brand_id', 'margin_percentage_from', 'margin_percentage_to', 'applied_on']
        
        for field in custom_fields:
            if field not in fields:
                fields.append(field)
        
        _logger.debug('[PRICELIST LOADER] Pricelist item fields: %s', fields)
        return fields

    def _get_all_pricelist_ids(self):
        """Get all pricelist IDs that should be loaded in POS.
        
        This includes:
        - Pricelists configured in POS config (available_pricelist_ids)
        - Pricelists assigned to active customers (partners)
        
        Returns:
            list: List of unique pricelist IDs
        """
        pricelist_ids = []
        
        if self.config_id.use_pricelist:
            try:
                # Get the POS configuration's available pricelists
                pricelist_ids.extend(self.config_id.available_pricelist_ids.ids)
            except Exception as e:
                _logger.error(
                    '[PRICELIST LOADER] Error getting POS config pricelists: %s', 
                    str(e)
                )
            
            try:
                # Get pricelists from customers (partners) using ORM
                customer_pricelists = self.env['res.partner'].search([
                    ('property_product_pricelist', '!=', False),
                    ('active', '=', True)
                ]).mapped('property_product_pricelist')
                pricelist_ids.extend(customer_pricelists.ids)
            except Exception as e:
                _logger.error(
                    '[PRICELIST LOADER] Error getting customer pricelists: %s', 
                    str(e)
                )
        
        # Remove duplicates while preserving order
        seen = set()
        unique_ids = [x for x in pricelist_ids if not (x in seen or seen.add(x))]
        
        _logger.debug('[PRICELIST LOADER] All pricelist IDs to load: %s', unique_ids)
        return unique_ids

    def _loader_params_product_pricelist(self):
        """CRITICAL FIX: Load ALL pricelists with their items"""
        params = super()._loader_params_product_pricelist()
        
        if self.config_id.use_pricelist:
            try:
                # Get all pricelist IDs using helper method
                all_pricelist_ids = self._get_all_pricelist_ids()
                
                # Update domain to include all pricelists
                if all_pricelist_ids:
                    params['search_params']['domain'] = [('id', 'in', all_pricelist_ids)]
            except Exception as e:
                _logger.error(
                    '[PRICELIST LOADER] Error in _loader_params_product_pricelist: %s', 
                    str(e)
                )
                # Continue with default behavior if error occurs
            
            # CRITICAL: Ensure we include pricelist items
            # Add a field to load the items
            if 'fields' not in params['search_params']:
                params['search_params']['fields'] = []
            
            # Ensure we have the fields we need
            if 'id' not in params['search_params']['fields']:
                params['search_params']['fields'].append('id')
            if 'name' not in params['search_params']['fields']:
                params['search_params']['fields'].append('name')
            if 'display_name' not in params['search_params']['fields']:
                params['search_params']['fields'].append('display_name')
            if 'discount_policy' not in params['search_params']['fields']:
                params['search_params']['fields'].append('discount_policy')
        
        return params

    def _pos_ui_models(self):
        """Override to ensure pricelists are loaded with items"""
        result = super()._pos_ui_models()
        
        # Get pricelists with items
        if 'product.pricelist' in result:
            params = result['product.pricelist']
            
            # Ensure we're loading all necessary pricelists
            if self.config_id.use_pricelist:
                try:
                    # Get all pricelist IDs using helper method
                    all_pricelist_ids = self._get_all_pricelist_ids()
                    
                    if all_pricelist_ids:
                        # Update the domain
                        params.setdefault('search_params', {}).setdefault('domain', [])
                        params['search_params']['domain'] = [('id', 'in', all_pricelist_ids)]
                except Exception as e:
                    _logger.error(
                        '[PRICELIST LOADER] Error in _pos_ui_models: %s', 
                        str(e)
                    )
                    # Continue with default behavior if error occurs
        
        return result

    def _loader_params_product_pricelist_item(self):
        """Ensure pricelist items are loaded with our custom fields"""
        params = super()._loader_params_product_pricelist_item()
        
        # Add our custom fields
        if 'fields' not in params.get('search_params', {}):
            params.setdefault('search_params', {})['fields'] = []
        
        fields_to_add = ['sh_brand_id', 'margin_percentage_from', 'margin_percentage_to', 'applied_on']
        for field in fields_to_add:
            if field not in params['search_params']['fields']:
                params['search_params']['fields'].append(field)
        
        return params

    def get_pricelist_by_id(self, pricelist_id):
        """Load a specific pricelist with its items for POS.
        
        This method is called from JavaScript via RPC on the current session.
        self is the session recordset (called with [[session_id], pricelist_id]).
        
        :param pricelist_id: The pricelist ID to load
        :return: Pricelist data with items, or None if error
        """
        # self is already the session recordset (called via RPC on the session)
        self.ensure_one()
        
        try:
            pricelist = self.env['product.pricelist'].browse(pricelist_id)
            if not pricelist.exists():
                _logger.error('[PRICELIST RPC] Pricelist %s does not exist', pricelist_id)
                return None
            
            # Get pricelist basic info
            pricelist_data = {
                'id': pricelist.id,
                'name': pricelist.name,
                'display_name': pricelist.display_name,
                'discount_policy': pricelist.discount_policy,
                'items': []
            }
        except Exception as e:
            _logger.error(
                '[PRICELIST RPC] Error loading pricelist %s: %s', 
                pricelist_id, 
                str(e)
            )
            return None
        
        try:
            # Get pricelist items with all necessary fields
            item_fields = self._product_pricelist_item_fields()
            items = self.env['product.pricelist.item'].search_read(
                [('pricelist_id', '=', pricelist_id)],
                item_fields
            )
            pricelist_data['items'] = items
            _logger.debug('[PRICELIST RPC] Loaded pricelist %s with %s items', pricelist_id, len(items))
        except Exception as e:
            _logger.error(
                '[PRICELIST RPC] Error loading pricelist items for pricelist %s: %s', 
                pricelist_id, 
                str(e)
            )
            # Return pricelist data without items rather than failing completely
            pricelist_data['items'] = []
        
        return pricelist_data