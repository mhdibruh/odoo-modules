odoo.define('sh_list_vt.pos_pricelist_rule', function (require) {
    'use strict';

    const models = require('point_of_sale.models');

    const OrderProto = models.Order.prototype;
    const _super_set_partner = OrderProto.set_partner;

    OrderProto.set_partner = function (partner) {
        // Call original behavior FIRST
        _super_set_partner.apply(this, arguments);

        if (!partner) {
            return;
        }

        const pricelist = partner.property_product_pricelist;
        if (!pricelist) {
            return;
        }

        // If pricelist already applied, do nothing
        if (this.pricelist && this.pricelist.id === pricelist.id) {
            return;
        }

        // Apply customer's pricelist
        this.set_pricelist(pricelist);

        // Force reprice ALL existing order lines
        const lines = this.get_orderlines();
        for (let i = 0; i < lines.length; i++) {
            const line = lines[i];
            line.set_quantity(line.get_quantity(), { keep_price: false });
        }
    };
});
