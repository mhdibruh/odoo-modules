# -*- coding: utf-8 -*-
{
    "name": "Pricelist margin",
    "version": "16.0.0.0.0",
    "category": "Sales",
    "summary": "Pricelist margin",
    "author": "Softarena",
    "website": "https://www.softarena.ma",
    "license": "LGPL-3",
    "depends": ["product", "sale", "point_of_sale", "sh_product_brand"],
    "data": [
        "views/product_pricelist_item_views.xml",

    ],
    "assets": {
        "point_of_sale.assets": [
            "sh_list_vt/static/src/js/pos_pricelist_constants.js",
            "sh_list_vt/static/src/js/pos_pricelist_utils.js",
            "sh_list_vt/static/src/js/pos_pricelist_filter.js",
            "sh_list_vt/static/src/js/pos_pricelist_calculator.js",
            "sh_list_vt/static/src/js/pos_pricelist_rpc.js",
            "sh_list_vt/static/src/js/pos_pricelist_brand.js",
        ],
    },
    "installable": True,
    "application": False,
}