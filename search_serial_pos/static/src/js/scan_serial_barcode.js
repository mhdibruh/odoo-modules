odoo.define('search_serial_pos.serial_scan', function (require) {
    'use strict';

    // Odoo 16 POS scanning happens through BarcodeReader -> ProductScreen barcode actions.
    // Lot/Serial barcodes are parsed as type 'lot' but ProductScreen maps it to 'error'.
    // The correct and minimal hook is to extend ProductScreen._barcodeErrorAction:
    // - If the scan was not handled as a product barcode, try stock.lot.name lookup and add the product.

    const Registries = require('point_of_sale.Registries');
    const ProductScreen = require('point_of_sale.ProductScreen');
    const rpc = require('web.rpc');

    function getCache(pos) {
        if (!pos) return null;
        if (!pos._serialToProductIdCache) pos._serialToProductIdCache = new Map(); // serial -> productId|null
        return pos._serialToProductIdCache;
    }

    async function getProductIdBySerial(pos, serial) {
        const cache = getCache(pos);
        if (cache && cache.has(serial)) return cache.get(serial);

        const companyId = (pos.company && pos.company.id) || pos.company_id || false;
        const domain = [['name', '=', serial], ['product_id.available_in_pos', '=', true]];
        if (companyId) {
            domain.push(['company_id', 'in', [false, companyId]]);
        }

        let pid = null;
        try {
            const res = await rpc.query({
                model: 'stock.lot',
                method: 'search_read',
                args: [domain, ['product_id']],
                kwargs: { limit: 1 },
            });
            pid = res?.[0]?.product_id?.[0] || null;
        } catch (_) {
            pid = null;
        }

        if (cache) cache.set(serial, pid);
        return pid;
    }

    const SerialProductScreen = (ProductScreen) =>
        class extends ProductScreen {
            async _barcodeErrorAction(code) {
                const serial = String(code?.code || code?.base_code || '').trim();
                if (serial) {
                    const pos = this.env && this.env.pos;
                    // RPC lookup is only needed if barcode wasn't recognized by Odoo.
                    // Keep this handler safe: any failure should fall back to the standard error popup.
                    const pid = await getProductIdBySerial(pos, serial);
                    if (pid) {
                        // Load the product in POS if not already present (single product, not heavy).
                        if (pos && pos._addProducts) {
                            await pos._addProducts([pid], false);
                        }
                        const product = pos && pos.db ? pos.db.get_product_by_id(pid) : null;
                        if (product) {
                            // Leverage Odoo's own lot/serial option builder (no popup when code.type === 'lot').
                            const lotCode = { type: 'lot', code: serial };
                            const options = await this._getAddProductOptions(product, lotCode);
                            if (options) {
                                this.currentOrder.add_product(product, options);
                                return;
                            }
                        }
                    }
                }
                return super._barcodeErrorAction(...arguments);
            }
        };

    Registries.Component.extend(ProductScreen, SerialProductScreen);
});