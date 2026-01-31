/** @odoo-module **/

import { Order } from "point_of_sale.models";
import Registries from "point_of_sale.Registries";

/**
 * Ensure the active order uses the customer's pricelist when the customer changes.
 *
 * Odoo already has Order.updatePricelist(newPartner), but it is not guaranteed to be
 * called from every code path (custom modules, barcode flows, etc).
 *
 * This patch:
 * - Calls updatePricelist from set_partner to cover all flows.
 * - Optimizes updatePricelist by turning it into a no-op when nothing changes
 *   (prevents double recomputation, which matters with big orders).
 */
const PartnerPricelistOrder = (Order) =>
    class extends Order {
        set_partner(partner) {
            super.set_partner(partner);
            // Always keep pricelist/fiscal position aligned with the selected customer.
            // updatePricelist is patched below to be cheap if nothing changes.
            if (this.updatePricelist) {
                this.updatePricelist(partner);
            }
        }

        updatePricelist(newPartner) {
            // Compute target pricelist / fiscal position just like core, but avoid
            // expensive recomputation when they are already the same.
            const defaultFiscalPosition = this.pos.fiscal_positions.find(
                (position) => position.id === this.pos.config.default_fiscal_position_id?.[0]
            );

            let targetFiscalPosition = defaultFiscalPosition;
            let targetPricelist = this.pos.default_pricelist;

            if (newPartner) {
                targetFiscalPosition = newPartner.property_account_position_id
                    ? this.pos.fiscal_positions.find(
                          (position) => position.id === newPartner.property_account_position_id[0]
                      )
                    : defaultFiscalPosition;

                const partnerPricelistId = newPartner.property_product_pricelist?.[0];
                targetPricelist =
                    (partnerPricelistId &&
                        this.pos.pricelists.find((pl) => pl.id === partnerPricelistId)) ||
                    this.pos.default_pricelist;
            }

            const currentFiscalPositionId = this.fiscal_position?.id || false;
            const currentPricelistId = this.pricelist?.id || false;
            const targetFiscalPositionId = targetFiscalPosition?.id || false;
            const targetPricelistId = targetPricelist?.id || false;

            if (
                currentFiscalPositionId === targetFiscalPositionId &&
                currentPricelistId === targetPricelistId
            ) {
                return;
            }

            return super.updatePricelist(newPartner);
        }
    };

Registries.Model.extend(Order, PartnerPricelistOrder);


