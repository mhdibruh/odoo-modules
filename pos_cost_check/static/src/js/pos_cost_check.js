odoo.define('pos_cost_check.PaymentScreen', function (require) {
    'use strict';

    const PaymentScreen = require('point_of_sale.PaymentScreen');
    const Registries = require('point_of_sale.Registries');

    const PosCostCheckPaymentScreen = PaymentScreen => class extends PaymentScreen {
        async _isOrderValid(isForceValidate) {
            const result = await super._isOrderValid(...arguments);
            if (!result) {
                return false;
            }

            try {
                // Check if current user has bypass permission
                const userBypass = this.env?.pos?.config?.user_bypass_pos_cost_check;
                if (userBypass === true) {
                    // User has bypass permission, skip validation
                    return result;
                }

                const costPct = this.env?.pos?.config?.cost_pct;
                if (!costPct || costPct <= 0 || costPct > 100) {
                    return result;
                }

                const order = this.currentOrder;
                if (!order || !order.get_orderlines) {
                    return result;
                }

                const orderlines = order.get_orderlines();
                if (!orderlines || orderlines.length === 0) {
                    return result;
                }

                const currencyRounding = this.env?.pos?.currency?.rounding || 0.01;

                for (const line of orderlines) {
                    if (!line) continue;

                    try {
                        const product = line.get_product?.();
                        if (!product) continue;

                        const cost = product.standard_price;
                        if (!cost || cost <= 0 || !isFinite(cost)) {
                            continue;
                        }

                        const minimumPriceWithoutTax = cost * (1 + costPct);
                        if (!isFinite(minimumPriceWithoutTax)) {
                            continue;
                        }

                        const taxes = line._getProductTaxesAfterFiscalPosition?.();
                        let minimumPriceWithTax = minimumPriceWithoutTax;
                        
                        if (taxes && Array.isArray(taxes) && taxes.length > 0 && line.compute_all) {
                            try {
                                const taxComputation = line.compute_all(taxes, minimumPriceWithoutTax, 1, currencyRounding);
                                if (taxComputation && typeof taxComputation.total_included === 'number' && isFinite(taxComputation.total_included)) {
                                    minimumPriceWithTax = taxComputation.total_included;
                                }
                            } catch (taxError) {
                                console.warn('Tax computation error:', taxError);
                            }
                        }

                        const allPrices = line.get_all_prices?.(1);
                        if (!allPrices || typeof allPrices.priceWithTax !== 'number' || !isFinite(allPrices.priceWithTax)) {
                            continue;
                        }

                        const unitPriceWithTax = allPrices.priceWithTax;

                        if (unitPriceWithTax < minimumPriceWithTax) {
                            const productName = product.display_name || product.name || 'Produit';
                            this.showPopup('ErrorPopup', {
                                title: this.env._t('Erreur de validation du prix'),
                                body: this.env._t(
                                    'Le prix de vente du produit "' + productName + '" (' + unitPriceWithTax.toFixed(2) + 
                                    ') est inférieur au prix minimum autorisé (' + minimumPriceWithTax.toFixed(2) + 
                                    ').\nVeuillez ajuster le prix avant de valider la commande.'
                                ),
                            });
                            return false;
                        }
                    } catch (lineError) {
                        console.warn('Error validating orderline:', lineError);
                        continue;
                    }
                }
            } catch (error) {
                console.error('Error in cost check validation:', error);
                return result;
            }

            return result;
        }
    };

    Registries.Component.extend(PaymentScreen, PosCostCheckPaymentScreen);
    return PaymentScreen;
});