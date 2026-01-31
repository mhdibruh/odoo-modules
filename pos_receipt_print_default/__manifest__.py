# -*- coding: utf-8 -*-
{
    "name": "POS receipt printing activation",
    "version": "16.0.0.0.0",
    "category": "Sales",
    "summary": "POS receipt printing activation",
    "author": "Softarena",
    "website": "https://www.softarena.ma",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": [
        "views/pos_invoice_check_view.xml",
    ],
    "assets": {
        "point_of_sale.assets": [
            "pos_receipt_print_default/static/src/js/pos_receipt_printing_activation.js",
        ],
    },
    "installable": True,
    "application": False,
}