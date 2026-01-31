# -*- coding: utf-8 -*-
{
    "name": "Brand Pricelist",
    "version": "16.0.0.0.0",
    "category": "Sales",
    "summary": "Brand Pricelist",
    "author": "Softarena",
    "website": "https://www.softarena.ma",
    "license": "LGPL-3",
    "depends": ["product", "sale", "point_of_sale", "sh_product_brand"],
    "data": [
        # Data Default
        "views/product_pricelist_item_views.xml",

    ],
    "assets": {
        # "point_of_sale.assets": [
        #     "brand_pricelist/static/src/js/pos_pricelist_brand.js",
        # ],
    },
    "installable": True,
    "application": False,
}