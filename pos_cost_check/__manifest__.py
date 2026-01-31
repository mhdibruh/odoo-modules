# -*- coding: utf-8 -*-
{
    "name": "POS Cost Check",
    "version": "16.0.0.0.0",
    "category": "Sales",
    "summary": "POS Cost Check",
    "author": "Softarena",
    "website": "https://www.softarena.ma",
    "license": "LGPL-3",
    "depends": ["product", "point_of_sale"],
    "data": [
        "views/product_field_pct_view.xml",
        "views/res_users_view.xml",
    ],
    "assets": {
        "point_of_sale.assets": [
            "pos_cost_check/static/src/js/pos_cost_check.js",
        ],
    },
    "installable": True,
    "application": False,
}