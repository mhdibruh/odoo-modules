/** @odoo-module **/

import {
    COMPUTE_PRICE_FIXED,
    COMPUTE_PRICE_PERCENTAGE,
    COMPUTE_PRICE_FORMULA,
    APPLIED_ON_PRODUCT_VARIANT,
    APPLIED_ON_PRODUCT,
    APPLIED_ON_CATEGORY,
    APPLIED_ON_GLOBAL,
    APPLIED_ON_BRAND,
    BASE_LIST_PRICE,
    BASE_STANDARD_PRICE,
    BASE_PRICELIST,
} from '@sh_list_vt/js/pos_pricelist_constants';
import { roundPrice } from '@sh_list_vt/js/pos_pricelist_utils';

/**
 * Check if a pricelist item applies to a specific product
 * @param {Object} item - Pricelist item
 * @param {Object} product - Product object
 * @param {Number} quantity - Quantity
 * @returns {Boolean} True if item applies to product
 */
export function itemAppliesToProduct(item, product, quantity) {
    // Check quantity range
    const minQty = item.min_quantity || 0;
    const maxQty = item.max_quantity || 0;
    
    if (minQty > 0 && quantity < minQty) {
        return false;
    }
    if (maxQty > 0 && quantity > maxQty) {
        return false;
    }
    
    // Check if item applies to this product
    const appliedOn = item.applied_on || APPLIED_ON_GLOBAL;
    let itemApplies = false;
    
    if (appliedOn === APPLIED_ON_PRODUCT_VARIANT || appliedOn === APPLIED_ON_PRODUCT) {
        // Product-specific item
        const itemProductId = Array.isArray(item.product_id) 
            ? item.product_id[0] 
            : (item.product_id?.id || item.product_id);
        if (itemProductId === product.id) {
            itemApplies = true;
        }
    } else if (appliedOn === APPLIED_ON_CATEGORY) {
        // Category-specific item
        const itemCategoryId = Array.isArray(item.categ_id) 
            ? item.categ_id[0] 
            : (item.categ_id?.id || item.categ_id);
        const productCategoryId = Array.isArray(product.categ_id) 
            ? product.categ_id[0] 
            : (product.categ_id?.id || product.categ_id);
        if (itemCategoryId && productCategoryId && itemCategoryId === productCategoryId) {
            itemApplies = true;
        }
    } else if (appliedOn === APPLIED_ON_GLOBAL || appliedOn === APPLIED_ON_BRAND) {
        // Global item or brand item (we've already filtered by brand)
        itemApplies = true;
    }
    
    return itemApplies;
}

/**
 * Calculate price from a pricelist item
 * @param {Object} item - Pricelist item
 * @param {Number} basePrice - Base price (list price)
 * @param {Object} product - Product object
 * @param {Object} effectivePricelist - Effective pricelist
 * @returns {Number|null} Calculated price or null if invalid
 */
export function calculatePriceFromItem(item, basePrice, product, effectivePricelist) {
    const computePrice = item.compute_price || COMPUTE_PRICE_FIXED;
    let itemPrice = basePrice;
    
    if (computePrice === COMPUTE_PRICE_FIXED) {
        // Fixed price
        itemPrice = item.fixed_price || basePrice;
        itemPrice = roundPrice(itemPrice);
    } else if (computePrice === COMPUTE_PRICE_PERCENTAGE) {
        // Percentage discount
        let discount = item.percent_price || 0;
        
        // Ensure discount is between 0 and 100
        if (discount < 0) {
            discount = 0;
        } else if (discount > 100) {
            discount = 100;
        }
        
        itemPrice = basePrice * (1 - discount / 100);
        itemPrice = roundPrice(itemPrice);
    } else if (computePrice === COMPUTE_PRICE_FORMULA) {
        // Formula-based price
        const base = item.base || BASE_LIST_PRICE;
        let baseValue = basePrice;
        
        if (base === BASE_PRICELIST && effectivePricelist) {
            // Use pricelist base - for now, use list price
            baseValue = basePrice;
        } else if (base === BASE_STANDARD_PRICE) {
            baseValue = product.standard_price || 0;
        }
        
        let priceDiscount = item.price_discount || 0;
        const priceSurcharge = item.price_surcharge || 0;
        const priceRound = item.price_round || 0;
        const priceMinMargin = item.price_min_margin || 0;
        const priceMaxMargin = item.price_max_margin || 0;
        
        // Convert to number if it's a string
        if (typeof priceDiscount === 'string') {
            priceDiscount = parseFloat(priceDiscount) || 0;
        }
        
        // CRITICAL FIX: price_discount in Odoo is stored as decimal (0-1), but might be serialized as percentage (0-100)
        // If price_discount >= 1 and <= 100, it's likely a percentage, so convert to decimal
        if (priceDiscount >= 1 && priceDiscount <= 100) {
            priceDiscount = priceDiscount / 100;
        } else if (priceDiscount > 100) {
            // If > 100, it's definitely wrong - cap at 1 (100% discount)
            priceDiscount = 1;
        }
        
        // Ensure price_discount is between 0 and 1
        if (priceDiscount < 0) {
            priceDiscount = 0;
        } else if (priceDiscount > 1 && priceDiscount <= 100) {
            // Double-check: if somehow still > 1 but <= 100, convert it
            priceDiscount = priceDiscount / 100;
        } else if (priceDiscount > 1) {
            // If still > 1 after all checks, something is wrong - cap it
            priceDiscount = 1;
        }
        
        // Formula: base * (1 - price_discount) + price_surcharge
        itemPrice = baseValue * (1 - priceDiscount) + priceSurcharge;
        
        // SAFETY CHECK: If price is negative, the discount was likely a percentage that wasn't converted
        if (itemPrice < 0 && priceDiscount > 0) {
            // Try converting discount from percentage to decimal
            const convertedDiscount = priceDiscount / 100;
            if (convertedDiscount <= 1) {
                priceDiscount = convertedDiscount;
                itemPrice = baseValue * (1 - priceDiscount) + priceSurcharge;
            }
        }
        
        // Round to avoid floating point precision issues
        itemPrice = roundPrice(itemPrice);
        
        // Apply rounding
        if (priceRound > 0) {
            itemPrice = Math.round(itemPrice / priceRound) * priceRound;
        }
        
        // Apply min/max margins
        if (priceMinMargin > 0) {
            itemPrice = Math.max(itemPrice, baseValue + priceMinMargin);
        }
        if (priceMaxMargin > 0) {
            itemPrice = Math.min(itemPrice, baseValue + priceMaxMargin);
        }
        
        // Final rounding to 2 decimal places
        itemPrice = roundPrice(itemPrice);
    }
    
    // Validate calculated price
    if (itemPrice !== null && itemPrice !== undefined && !isNaN(itemPrice) && isFinite(itemPrice) && itemPrice >= 0) {
        return itemPrice;
    }
    
    return null;
}

/**
 * Calculate price from filtered pricelist items
 * @param {Array} sortedItems - Sorted pricelist items (already filtered and sorted)
 * @param {Number} basePrice - Base price (list price)
 * @param {Number} quantity - Quantity
 * @param {Object} product - Product object
 * @param {Object} effectivePricelist - Effective pricelist
 * @returns {Number|null} Calculated price or null if no valid price found
 */
export function calculatePriceFromItems(sortedItems, basePrice, quantity, product, effectivePricelist) {
    // Safety check: ensure sortedItems is an array
    if (!sortedItems || !Array.isArray(sortedItems) || sortedItems.length === 0) {
        return null;
    }
    
    for (const item of sortedItems) {
        // Safety check: skip invalid items
        if (!item) {
            continue;
        }
        // Check if item applies to this product
        if (!itemAppliesToProduct(item, product, quantity)) {
            continue;
        }
        
        // Calculate price based on compute_price type
        const calculatedPrice = calculatePriceFromItem(item, basePrice, product, effectivePricelist);
        
        if (calculatedPrice !== null) {
            return calculatedPrice;
        }
    }
    
    return null;
}

