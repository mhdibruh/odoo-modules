# -*- coding: utf-8 -*-
{
    "name": "Pricelist POS Change",
    "version": "16.0.0.0.0",
    "category": "Sales/Point of Sale",
    "summary": "Load all pricelists in POS instead of only configured ones",
    "author": "Softarena",
    "website": "https://www.softarena.ma",
    "license": "LGPL-3",
    "depends": ["product", "sale", "point_of_sale"],
    "data": [],
    "assets": {
        "point_of_sale.assets": [
            "pricelist_pos_change/static/src/js/pos_partner_pricelist.js",
        ],
    },
    "installable": True,
    "application": False,
}