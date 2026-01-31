# -*- coding: utf-8 -*-
{
    "name": "E2E Transfert",
    "version": "16.0.0.0.0",
    "category": "Sales",
    "summary": "E2E PURCHASE Transfert",
    "author": "mhd",
    "license": "LGPL-3",
    "depends": ["product", "purchase", "sale", "account"],
    "data": [
        "security/ir.model.access.csv",
        "views/inter_company_purchase_wizard_view.xml",
        "views/purchase_order_view.xml",
        "views/sale_order_view.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "b2b_sale_transfert/static/src/js/close_wizard_notification.js",
        ],
    },
    "installable": True,
    "application": False,
}