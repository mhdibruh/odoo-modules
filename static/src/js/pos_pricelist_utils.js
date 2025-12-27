/** @odoo-module **/

import { PRICE_ROUNDING_FACTOR } from '@sh_list_vt/js/pos_pricelist_constants';

/**
 * Round price to 2 decimal places
 * @param {Number} price - Price to round
 * @returns {Number} Rounded price
 */
export function roundPrice(price) {
    return Math.round(price * PRICE_ROUNDING_FACTOR) / PRICE_ROUNDING_FACTOR;
}

/**
 * Extract brand ID from various data formats
 * Brand can be: [id, name], {id: x, name: y}, or just id
 * @param {*} brandData - Brand data in various formats
 * @returns {Number|null} Brand ID or null
 */
export function extractBrandId(brandData) {
    if (!brandData) {
        return null;
    }
    
    if (Array.isArray(brandData)) {
        return brandData[0];
    } else if (typeof brandData === 'object' && brandData.id) {
        return brandData.id;
    } else if (brandData !== false && brandData !== null) {
        return brandData;
    }
    
    return null;
}

/**
 * Calculate product's current margin percentage
 * Formula: (PV - Cost) / PV * 100, where PV is list_price and Cost is standard_price
 * @param {Object} product - Product object
 * @returns {Number} Margin percentage (0.0 if PV is 0)
 */
export function calculateProductMargin(product) {
    const pv = product.lst_price || 0.0;
    const cost = product.standard_price || 0.0;
    
    if (pv <= 0) {
        return 0.0;
    }
    
    return ((pv - cost) / cost) * 100.0;
}

/**
 * Get POS instance from product
 * @param {Object} product - Product object
 * @returns {Object|null} POS instance or null
 */
export function getPosInstance(product) {
    try {
        // Method 1: Try this.env.pos
        if (product.env && product.env.pos) {
            return product.env.pos;
        }
        
        // Method 2: Try global odoo reference
        if (typeof odoo !== 'undefined') {
            if (odoo.__DEBUG__ && odoo.__DEBUG__.pos) {
                return odoo.__DEBUG__.pos;
            }
        }
        
        // Method 3: Try to get from Product model's pos property if it exists
        if (product.pos) {
            return product.pos;
        }
    } catch (error) {
        console.error('[PRICELIST] Error getting POS instance:', error);
    }
    
    return null;
}

/**
 * Get the effective pricelist to use for price calculation
 * This ensures we use the customer's pricelist from the order if available
 * @param {Object} product - Product object
 * @param {Object} pricelist - Initial pricelist
 * @param {Object} pos - POS instance
 * @returns {Object|null} Effective pricelist to use, or null if not available
 */
export function getEffectivePricelist(product, pricelist, pos) {
    // If no pricelist provided, return null
    if (!pricelist) {
        return null;
    }
    
    let effectivePricelist = pricelist;
    
    if (!pos) {
        return effectivePricelist;
    }
    
    try {
        // Try to get order
        let order = null;
        if (typeof pos.get_order === 'function') {
            order = pos.get_order();
        } else if (pos.order) {
            order = pos.order;
        } else if (pos.get && typeof pos.get === 'function') {
            order = pos.get('selectedOrder');
        }
        
        if (order && order.pricelist) {
            // Always use the order's pricelist if it exists (customer's pricelist)
            effectivePricelist = order.pricelist;
        }
    } catch (error) {
        console.error('[PRICELIST] Error getting order pricelist:', error);
    }
    
    // Validate effectivePricelist before accessing properties
    if (!effectivePricelist || !effectivePricelist.id) {
        return pricelist || null;
    }
    
    // If the pricelist has no items, try to get it from pos.pricelists
    if (effectivePricelist && (!effectivePricelist.items || effectivePricelist.items.length === 0)) {
        if (pos.pricelists && Array.isArray(pos.pricelists)) {
            const pricelistWithItems = pos.pricelists.find(pl => pl && pl.id === effectivePricelist.id);
            if (pricelistWithItems && pricelistWithItems.items && pricelistWithItems.items.length > 0) {
                effectivePricelist = pricelistWithItems;
            }
        }
    }
    
    // Double-check: Also check if order has a different pricelist that we should use
    if (pos.get_order) {
        try {
            const currentOrder = pos.get_order();
            if (currentOrder && currentOrder.pricelist && currentOrder.pricelist.id) {
                // Only compare if both have valid IDs
                if (effectivePricelist && effectivePricelist.id && currentOrder.pricelist.id !== effectivePricelist.id) {
                    const orderPricelistWithItems = pos.pricelists 
                        ? pos.pricelists.find(pl => pl && pl.id === currentOrder.pricelist.id) 
                        : null;
                    if (orderPricelistWithItems && orderPricelistWithItems.items && orderPricelistWithItems.items.length > 0) {
                        effectivePricelist = orderPricelistWithItems;
                    } else if (currentOrder.pricelist.items && currentOrder.pricelist.items.length > 0) {
                        effectivePricelist = currentOrder.pricelist;
                    } else {
                        effectivePricelist = currentOrder.pricelist;
                    }
                } else if (currentOrder.pricelist.items && currentOrder.pricelist.items.length > 0 && 
                          effectivePricelist && (!effectivePricelist.items || effectivePricelist.items.length === 0)) {
                    effectivePricelist = currentOrder.pricelist;
                }
            }
        } catch (error) {
            console.error('[PRICELIST] Error checking current order pricelist:', error);
        }
    }
    
    // Final validation before returning
    if (!effectivePricelist || !effectivePricelist.id) {
        return pricelist || null;
    }
    
    return effectivePricelist;
}

