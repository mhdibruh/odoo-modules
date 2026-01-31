// /** @odoo-module **/

// import { Product } from "point_of_sale.models";
// import Registries from "point_of_sale.Registries";

// const APPLIED_ON_BRAND = "brand";

// /**
//  * Normalize many2one / object / array to id
//  */
// function toId(v) {
//     if (!v) return null;
//     if (Array.isArray(v)) return v[0];
//     if (typeof v === "object") return v.id || null;
//     return v;
// }

// const BrandAppliedOnProduct = (Product) => class extends Product {

//     get_price(pricelist, quantity) {
//         // ---- FAST EXIT (hot path) -----------------------------------------
//         if (!pricelist || !pricelist.items || !pricelist.items.length) {
//             return super.get_price(pricelist, quantity);
//         }

//         const productBrandId = toId(this.sh_brand_id);
//         if (!productBrandId) {
//             // Product has no brand → brand rules NEVER apply
//             return super.get_price(pricelist, quantity);
//         }

//         // ---- FILTER ONLY RELEVANT BRAND RULES ------------------------------
//         let matchedRule = null;

//         for (let i = 0; i < pricelist.items.length; i++) {
//             const item = pricelist.items[i];
//             if (!item) continue;

//             // 1️⃣ Must be applied on brand
//             if (item.applied_on !== APPLIED_ON_BRAND) continue;

//             // 2️⃣ Quantity condition
//             if (item.min_quantity && quantity < item.min_quantity) continue;

//             // 3️⃣ Brand MUST match
//             const ruleBrandId = toId(item.sh_brand_id);
//             if (!ruleBrandId || ruleBrandId !== productBrandId) continue;

//             // First valid rule wins (same as Odoo core)
//             matchedRule = item;
//             break;
//         }

//         // ---- NO MATCH → FALLBACK TO CORE LOGIC -----------------------------
//         if (!matchedRule) {
//             return super.get_price(pricelist, quantity);
//         }

//         // ---- PRICE COMPUTATION (minimal, deterministic) -------------------
//         let basePrice = this.lst_price || 0;

//         if (matchedRule.base === "standard_price") {
//             basePrice = this.standard_price || 0;
//         }

//         // Apply computation exactly once
//         switch (matchedRule.compute_price) {
//             case "fixed":
//                 return matchedRule.fixed_price;

//             case "percentage":
//                 return basePrice * (1 - matchedRule.percent_price / 100);

//             default:
//                 let price = basePrice * (1 - (matchedRule.price_discount || 0) / 100);
//                 if (matchedRule.price_surcharge) {
//                     price += matchedRule.price_surcharge;
//                 }
//                 return price;
//         }
//     }
// };

// Registries.Model.extend(Product, BrandAppliedOnProduct);
