/** @odoo-module **/

import { Product, Order } from 'point_of_sale.models';
import Registries from 'point_of_sale.Registries';

// Import utility modules
import { 
    getPosInstance, 
    getEffectivePricelist, 
    extractBrandId, 
    calculateProductMargin 
} from '@sh_list_vt/js/pos_pricelist_utils';
import { 
    filterPricelistItems, 
    sortPricelistItemsBySequence 
} from '@sh_list_vt/js/pos_pricelist_filter';
import { 
    calculatePriceFromItems 
} from '@sh_list_vt/js/pos_pricelist_calculator';
import { 
    loadPricelistViaRpc,
    getRpcService,
    getSessionId
} from '@sh_list_vt/js/pos_pricelist_rpc';

/**
 * BrandProduct extends the Product model to filter pricelist items by brand.
 * 
 * OPTIMIZED HYBRID VERSION:
 * - When NO filtering needed → Delegate to Odoo's native super.get_price() (fast)
 * - When filtering IS needed → Use manual calculation with filtered items (correct)
 * 
 * This override ensures that when a product has a brand, only pricelist items
 * matching that brand are used for price calculation. Global pricelist items
 * (without a brand) are excluded for branded products.
 */
const BrandProduct = (Product) => class BrandProduct extends Product {
    /**
     * @override
     * Calculate product price using pricelist, filtering items by brand.
     * 
     * OPTIMIZED HYBRID APPROACH:
     * 1. Early exit checks to skip unnecessary work
     * 2. If no brand/margin filtering needed → delegate to super.get_price() (fast path)
     * 3. If filtering needed → filter items and calculate price manually (correct path)
     * 
     * For products with a brand:
     * - Only pricelist items matching the product's brand are considered
     * - Global pricelist items (without brand) are excluded
     * - If no matching brand items exist, returns the list price (no discount)
     * 
     * For products without a brand:
     * - Uses the standard pricelist calculation (all items considered)
     * 
     * @param {Object} pricelist - The pricelist object containing items
     * @param {Number} quantity - The quantity for price calculation
     * @returns {Number} The calculated price
     */
    get_price(pricelist, quantity) {
        // 1. VALIDATION: If no pricelist provided, return list price
        if (!pricelist) {
            return this.lst_price || 0;
        }
            
        // 2. GET POS INSTANCE
        const pos = getPosInstance(this);
        
        // 3. GET EFFECTIVE PRICELIST (customer's pricelist from order if available)
        let effectivePricelist = getEffectivePricelist(this, pricelist, pos);
        
        // Validate effectivePricelist before proceeding
        if (!effectivePricelist || !effectivePricelist.id) {
            // Fallback to original pricelist if available, otherwise use list price
            if (pricelist && pricelist.id) {
                effectivePricelist = pricelist;
            } else {
                return this.lst_price || 0;
            }
        }
        
        // 4. EARLY EXIT: If no items, delegate directly to Odoo
        if (!effectivePricelist.items || effectivePricelist.items.length === 0) {
            return this._callSuperGetPrice(effectivePricelist, quantity);
        }
        
        // 5. EXTRACT BRAND ID (once)
        const productBrandId = extractBrandId(this.sh_brand_id);
        
        // 6. CHECK IF MARGIN FILTERING IS NEEDED (avoid unnecessary margin calculation)
        const needsMarginFilter = effectivePricelist.items.some(item => 
            item && (item.margin_percentage_from || item.margin_percentage_to)
        );
        
        // 7. CHECK IF BRAND FILTERING IS NEEDED
        const needsBrandFilter = effectivePricelist.items.some(item => 
            item && (item.applied_on === 'brand' || item.applied_on === '5_brand') && item.sh_brand_id
        );
        
        // 8. FAST PATH: If no custom filtering needed, delegate directly to Odoo
        if (!productBrandId && !needsMarginFilter && !needsBrandFilter) {
            // No brand on product and no margin/brand rules → use Odoo's native logic
            return this._callSuperGetPrice(effectivePricelist, quantity);
        }
        
        // 9. CALCULATE MARGIN ONLY IF NEEDED (expensive operation)
        const productMarginPct = needsMarginFilter ? calculateProductMargin(this) : 0;
        
        // 10. FILTER ITEMS BY BRAND AND MARGIN (fast operation)
        const filteredItems = filterPricelistItems(
            effectivePricelist.items,
            productBrandId,
            productMarginPct
        );
        
        // 11. HANDLE FILTERED RESULTS
        if (filteredItems.length === 0) {
            // No matching items found - return list price without discount
            return this.lst_price || 0;
        }
        
        // 12. OPTIMIZATION: If all items passed (no filtering occurred), use Odoo's native logic
        if (filteredItems.length === effectivePricelist.items.length) {
            return this._callSuperGetPrice(effectivePricelist, quantity);
        }
        
        // 13. FILTERING OCCURRED → USE MANUAL CALCULATION
        // Sort filtered items by sequence (lower sequence = higher priority)
        const sortedItems = sortPricelistItemsBySequence(filteredItems);
        
        // Log for debugging
        console.log(
            '[PRICELIST] Filtered:', 
            effectivePricelist.name || effectivePricelist.id, 
            '|', 
            filteredItems.length, 
            'of', 
            effectivePricelist.items.length, 
            'items match'
        );
        
        // Calculate price from filtered and sorted items
        // We MUST use manual calculation here because Odoo's native get_price()
        // doesn't use the items property we set - it accesses items differently
        const basePrice = this.lst_price || 0;
        const calculatedPrice = calculatePriceFromItems(
            sortedItems,
            basePrice,
            quantity,
            this,
            effectivePricelist
        );
        
        // If valid price was calculated, return it
        if (calculatedPrice !== null && calculatedPrice !== undefined) {
            return calculatedPrice;
        }
        
        // Fallback to list price if no valid price calculated
        return this.lst_price || 0;
    }
    
    /**
     * Helper method to safely call super.get_price() with validation
     * Used for the fast path when no brand/margin filtering is needed
     * @param {Object} pricelist - Pricelist to use
     * @param {Number} quantity - Quantity for calculation
     * @returns {Number} Calculated price
     */
    _callSuperGetPrice(pricelist, quantity) {
        // Validate pricelist before calling super
        if (!pricelist || !pricelist.id) {
            return this.lst_price || 0;
        }
        
        let price = null;
        try {
            price = super.get_price(pricelist, quantity);
            
            // Validate the calculated price
            if (price === null || price === undefined || isNaN(price) || !isFinite(price)) {
                console.warn('[PRICELIST] Invalid price from super.get_price(), using list price');
                price = this.lst_price || 0;
            }
            
            // Ensure price is not negative
            if (price < 0) {
                console.warn('[PRICELIST] Negative price from super.get_price(), using list price');
                price = this.lst_price || 0;
            }
        } catch (error) {
            console.error('[PRICELIST] Error in super.get_price():', error);
            price = this.lst_price || 0;
        }
        
        return price;
    }
};

// Register the Product model override
Registries.Model.extend(Product, BrandProduct);

/**
 * OrderWithPricelist extends the Order model to update pricelist when customer is selected.
 * 
 * When a customer is selected, this override ensures the order's pricelist is updated
 * to use the customer's pricelist (if they have one), so that product prices reflect
 * the customer's pricing rules.
 * 
 * We override updatePricelist because that's the method that Odoo calls when a customer
 * is selected (after set_partner). This ensures we properly handle the pricelist update.
 */
const OrderWithPricelist = (Order) => class OrderWithPricelist extends Order {
    /**
     * @override
     * Update the order's pricelist to use the customer's pricelist when a customer is selected.
     * This method is called by Odoo when a customer is selected.
     */
    updatePricelist(newPartner) {
        // Extract partner's pricelist ID BEFORE calling parent
        let partnerPricelistId = null;
        if (newPartner && newPartner.property_product_pricelist) {
            partnerPricelistId = Array.isArray(newPartner.property_product_pricelist) 
                ? newPartner.property_product_pricelist[0] 
                : newPartner.property_product_pricelist;
        }
        
        // Check if partner's pricelist is in pos.pricelists BEFORE calling parent
        let partnerPricelistInPos = null;
        if (partnerPricelistId && this.pos && this.pos.pricelists && Array.isArray(this.pos.pricelists)) {
            partnerPricelistInPos = this.pos.pricelists.find(pl => pl.id === partnerPricelistId);
        }
        
        // Call parent method first - this handles the standard pricelist update
        super.updatePricelist(...arguments);
        
        // Verify the pricelist has items loaded
        if (this.pricelist && (!this.pricelist.items || this.pricelist.items.length === 0)) {
            // Try to find the pricelist in pos.pricelists and use that one (it might have items)
            if (this.pos && this.pos.pricelists && Array.isArray(this.pos.pricelists)) {
                const pricelistWithItems = this.pos.pricelists.find(pl => pl.id === this.pricelist.id);
                if (pricelistWithItems && pricelistWithItems.items && pricelistWithItems.items.length > 0) {
                    this.pricelist = pricelistWithItems;
                }
            }
        }
        
        // CRITICAL FIX: If the parent updatePricelist didn't find the customer's pricelist,
        // we need to manually find it and set it. This happens when the pricelist is not
        // in the POS config's available_pricelist_ids, but we still want to use it.
        let isLoadingPricelistViaRPC = false; // Track if we're loading pricelist asynchronously
        
        if (newPartner && newPartner.property_product_pricelist && this.pos && this.pos.pricelists) {
            const partnerPricelistId = Array.isArray(newPartner.property_product_pricelist) 
                ? newPartner.property_product_pricelist[0] 
                : newPartner.property_product_pricelist;
            
            // Check if the order's pricelist matches the partner's pricelist
            if (this.pricelist && this.pricelist.id !== partnerPricelistId) {
                // Try to find the partner's pricelist in pos.pricelists
                const partnerPricelist = this.pos.pricelists.find(pl => pl.id === partnerPricelistId);
                
                if (partnerPricelist) {
                    this.pricelist = partnerPricelist;
                    console.log(
                        '[PRICELIST] Pricelist updated:', 
                        this.pricelist.name || this.pricelist.id, 
                        '| Items:', 
                        this.pricelist.items ? this.pricelist.items.length : 0
                    );
                } else {
                    // Mark that we're loading via RPC - don't recalculate prices yet
                    isLoadingPricelistViaRPC = true;
                    
                    // Load the pricelist dynamically via RPC
                    const self = this;
                    loadPricelistViaRpc(
                        this,
                        partnerPricelistId,
                        function(pricelistData) {
                                    self._applyLoadedPricelist(pricelistData);
                        },
                        function(error) {
                                console.error('[PRICELIST] Error loading pricelist via RPC:', error);
                                // Recalculate with current pricelist if RPC fails
                                self._recalculateOrderlinePrices();
                        }
                    );
                    
                    // If RPC service is not available, reset flag
                    if (!getRpcService(this) || !getSessionId(this)) {
                        isLoadingPricelistViaRPC = false;
                    }
                }
            }
        }
        
        // Force price recalculation for all orderlines to update prices immediately
        // Only do this if:
        // 1. Pricelist has items (synchronous update)
        // 2. We're NOT loading pricelist via RPC (that will recalculate in _applyLoadedPricelist)
        // 3. Pricelist matches partner's pricelist (or no partner pricelist specified)
        if (!isLoadingPricelistViaRPC && this.pricelist && this.pricelist.items && this.pricelist.items.length > 0) {
            this._recalculateOrderlinePrices();
        }
        
        // Log final pricelist info
        if (this.pricelist) {
            console.log(
                '[PRICELIST] Active pricelist:', 
                this.pricelist.name || this.pricelist.id, 
                '| Items:', 
                this.pricelist.items ? this.pricelist.items.length : 0
            );
        }
    }
    
    /**
     * Helper method to recalculate prices for all orderlines
     */
    _recalculateOrderlinePrices() {
        if (this.orderlines && this.orderlines.length > 0 && this.pricelist) {
            this.orderlines.forEach(line => {
                if (line.product) {
                    // Only update price if not manually set
                    const priceManuallySet = line.price_manually_set || line.is_price_locked || false;
                    if (!priceManuallySet) {
                        try {
                            const newPrice = line.product.get_price(this.pricelist, line.get_quantity());
                            // Validate price before setting
                            if (newPrice !== null && newPrice !== undefined && !isNaN(newPrice) && isFinite(newPrice) && newPrice >= 0) {
                                line.set_unit_price(newPrice);
                            }
                        } catch (error) {
                            console.error('[PRICELIST] Error recalculating price for line:', error);
                        }
                    }
                }
            });
            
            // Trigger UI update if available
            if (this.trigger && typeof this.trigger === 'function') {
                try {
                    this.trigger('change', this);
                } catch (error) {
                    console.error('[PRICELIST] Error triggering UI update:', error);
                    // Continue execution even if trigger fails
                }
            }
        }
    }
    
    /**
     * Helper method to apply a loaded pricelist to the order
     */
    _applyLoadedPricelist(pricelistData) {
        // Validate pricelist data
        if (!pricelistData || !pricelistData.id) {
            console.error('[PRICELIST] Invalid pricelist data');
            return;
        }
        
        // Add the pricelist to pos.pricelists if not already there
        if (this.pos && this.pos.pricelists && Array.isArray(this.pos.pricelists)) {
            const existingIndex = this.pos.pricelists.findIndex(pl => pl.id === pricelistData.id);
            if (existingIndex >= 0) {
                // Update existing pricelist
                this.pos.pricelists[existingIndex] = pricelistData;
            } else {
                // Add new pricelist
                this.pos.pricelists.push(pricelistData);
            }
        }
        
        // Update order's pricelist
        this.pricelist = pricelistData;
        console.log(
            '[PRICELIST] Pricelist loaded and applied:', 
            this.pricelist.name || this.pricelist.id, 
            '| Items:', 
            this.pricelist.items ? this.pricelist.items.length : 0
        );
        
        // Recalculate prices for all orderlines using the helper method
        this._recalculateOrderlinePrices();
    }
};

// Register the Order model override
Registries.Model.extend(Order, OrderWithPricelist);
