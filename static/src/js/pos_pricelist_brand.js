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
 * This override ensures that when a product has a brand, only pricelist items
 * matching that brand are used for price calculation. Global pricelist items
 * (without a brand) are excluded for branded products.
 */
const BrandProduct = (Product) => class BrandProduct extends Product {
    /**
     * @override
     * Calculate product price using pricelist, filtering items by brand.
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
        // If no pricelist provided, return list price
        if (!pricelist) {
            return this.lst_price || 0;
        }
        
        // Get POS instance
        const pos = getPosInstance(this);
        
        // Get effective pricelist (customer's pricelist from order if available)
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
        
        // Extract product brand ID
        const productBrandId = extractBrandId(this.sh_brand_id);
        
        // Calculate product's current margin percentage for margin-based filtering
        const productMarginPct = calculateProductMargin(this);
        
        // Apply brand and margin filtering if pricelist has items
        if (effectivePricelist.items && effectivePricelist.items.length > 0) {
            // Filter pricelist items by brand and margin
            const filteredItems = filterPricelistItems(
                effectivePricelist.items,
                productBrandId,
                productMarginPct
            );
            
            // If matching items exist, use them for price calculation
            if (filteredItems.length > 0) {
                // Log pricelist info and applied rules
                console.log(
                    '[PRICELIST] Using pricelist:', 
                    effectivePricelist.name || effectivePricelist.id, 
                    '| Items:', 
                    filteredItems.length, 
                    'of', 
                    effectivePricelist.items.length, 
                    'matched'
                );
                
                // Sort filtered items by sequence (lower sequence = higher priority)
                const sortedItems = sortPricelistItemsBySequence(filteredItems);
                
                // Calculate price from filtered and sorted items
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
            } else {
                // No matching items found - return list price without discount
                return this.lst_price || 0;
            }
        }
        
        // Default behavior: use effective pricelist (for products without brands and no filtering needed)
        // Make sure effectivePricelist is still valid before calling super
        if (!effectivePricelist || !effectivePricelist.id) {
            return this.lst_price || 0;
        }
        
        let price = null;
        try {
            price = super.get_price(effectivePricelist, quantity);
            // Validate the calculated price
            if (price === null || price === undefined || isNaN(price) || !isFinite(price)) {
                console.warn('[PRICELIST] Invalid price calculated, using list price');
                price = this.lst_price || 0;
            }
            // Ensure price is not negative
            if (price < 0) {
                console.warn('[PRICELIST] Negative price calculated, using list price');
                price = this.lst_price || 0;
            }
        } catch (error) {
            console.error('[PRICELIST] Error in price calculation:', error);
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
