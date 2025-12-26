/** @odoo-module **/

import { APPLIED_ON_BRAND, APPLIED_ON_BRAND_ALT, DEFAULT_SEQUENCE } from '@sh_list_vt/js/pos_pricelist_constants';
import { extractBrandId } from '@sh_list_vt/js/pos_pricelist_utils';

/**
 * Filter pricelist items by brand and margin percentage
 * 
 * Brand filtering logic (matches backend logic):
 * - If applied_on='brand' AND sh_brand_id is set, it ONLY applies to products with that brand
 * - If applied_on is NOT 'brand' (global item), it applies to ALL products (regardless of product brand)
 * 
 * Margin filtering:
 * - If item has margin_percentage_from or margin_percentage_to, only include items where
 *   the product's margin is within the range
 * - If both are 0 or false, the item applies to all margins
 * 
 * @param {Array} items - Pricelist items to filter
 * @param {Number|null} productBrandId - Product's brand ID
 * @param {Number} productMarginPct - Product's margin percentage
 * @returns {Array} Filtered pricelist items
 */
export function filterPricelistItems(items, productBrandId, productMarginPct) {
    // Safety check: ensure items is an array
    if (!items || !Array.isArray(items)) {
        return [];
    }
    
    return items.filter(item => {
        // Safety check: skip invalid items
        if (!item) {
            return false;
        }
        // Check if this item is brand-specific
        const isBrandSpecific = item.applied_on === APPLIED_ON_BRAND || item.applied_on === APPLIED_ON_BRAND_ALT;
        
        // Extract item brand ID if brand-specific
        let itemBrandId = null;
        if (isBrandSpecific && item.sh_brand_id) {
            itemBrandId = extractBrandId(item.sh_brand_id);
        }
        
        // If item is brand-specific (applied_on='brand'), it ONLY applies to products with that exact brand
        if (isBrandSpecific && itemBrandId) {
            if (productBrandId !== itemBrandId) {
                return false;
            }
        }
        // If item is NOT brand-specific (global item), it applies to all products
        
        // Margin percentage filtering
        const marginFrom = item.margin_percentage_from || 0;
        const marginTo = item.margin_percentage_to || 0;
        
        // Only filter by margin if at least one margin field is set (non-zero)
        if (marginFrom > 0 || marginTo > 0) {
            if (productMarginPct < marginFrom || (marginTo > 0 && productMarginPct > marginTo)) {
                return false;
            }
        }
        
        return true;
    });
}

/**
 * Sort pricelist items by sequence (lower sequence = higher priority)
 * @param {Array} items - Pricelist items to sort
 * @returns {Array} Sorted pricelist items
 */
export function sortPricelistItemsBySequence(items) {
    // Safety check: ensure items is an array
    if (!items || !Array.isArray(items)) {
        return [];
    }
    
    return items.slice().sort((a, b) => {
        const seqA = a.sequence !== undefined ? a.sequence : DEFAULT_SEQUENCE;
        const seqB = b.sequence !== undefined ? b.sequence : DEFAULT_SEQUENCE;
        return seqA - seqB;
    });
}

