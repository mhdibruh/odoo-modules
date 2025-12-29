# -*- coding: utf-8 -*-
{
    "name": "Pricelist margin",
    "version": "16.0.0.0.0",
    "category": "Sales",
    "summary": "Pricelist margin",
    "author": "Softarena",
    "website": "https://www.softarena.ma",
    "license": "LGPL-3",
    "depends": ["product", "sale", "point_of_sale"],
    "data": [
        "views/product_pricelist_item_views.xml",

    ],
    "assets": {
        "point_of_sale.assets": [
            "sh_list_vt/static/src/js/pos_pricelist_rule.js",
        ],
    },
    "installable": True,
    "application": False,
}