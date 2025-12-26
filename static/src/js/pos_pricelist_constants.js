/** @odoo-module **/

/**
 * Constants for pricelist calculations and filtering
 */
export const PRICE_ROUNDING_FACTOR = 100;
export const DEFAULT_SEQUENCE = 999;
export const APPLIED_ON_BRAND = 'brand';
export const APPLIED_ON_BRAND_ALT = '3_brand';
export const APPLIED_ON_PRODUCT_VARIANT = '0_product_variant';
export const APPLIED_ON_PRODUCT = '1_product';
export const APPLIED_ON_CATEGORY = '2_product_category';
export const APPLIED_ON_GLOBAL = '3_global';

export const COMPUTE_PRICE_FIXED = 'fixed';
export const COMPUTE_PRICE_PERCENTAGE = 'percentage';
export const COMPUTE_PRICE_FORMULA = 'formula';

export const BASE_LIST_PRICE = 'list_price';
export const BASE_STANDARD_PRICE = 'standard_price';
export const BASE_PRICELIST = 'pricelist';

