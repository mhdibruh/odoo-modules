{
    "name": "POS Warranty PDF",
    "version": "16.0.1.0.0",
    "category": "Point of Sale",
    "summary": "Add a Print Warranty button on POS receipt screen to download a warranty PDF",
    "author": "mhd",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "web"],
    "data": [
        "report/pos_warranty_report.xml",
        "report/pos_warranty_templates.xml",
    ],
    "assets": {
        "point_of_sale.assets": [
            "warranty_print/static/src/js/pos_warranty.js",
        ],
    },
    "installable": True,
    "application": False,
}


