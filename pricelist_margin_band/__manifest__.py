# -*- coding: utf-8 -*-
{
    "name": "Pricelist Margin Bands",
    "version": "16.0.1.0.0",
    "category": "Sales",
    "summary": "Pricelist rules based on margin% bands with custom formulas (discount/divide/margin factor).",
    "author": "Softarena",
    "website": "https://www.softarena.ma",
    "license": "LGPL-3",
    "depends": ["product", "sale"],
    "data": [
        # Data Default
        'data/pricelist.xml',
        'data/pricelist_items_client_exceptionnel.xml',
        'data/pricelist_items_grand_compte.xml',
        'data/pricelist_items_moyen_compte.xml',
        'data/pricelist_items_petit_compte.xml',
        "views/product_pricelist_item_views.xml",

    ],
    "installable": True,
    "application": False,
}
