{
    "name": "Barcode Printing Format - ZPL 50x25 Custom",
    "version": "16.0.1.0.0",
    "category": "Inventory/Inventory",
    "summary": "Adds a 5x2.5cm customizable ZPL label format to the existing label printing wizard (Zebra).",
    "author": "mhd",
    "license": "LGPL-3",
    "depends": [
        "base",
        "web",
        "product",
        "stock",
        ],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/cron.xml",
        "views/label_config_views.xml",
        "views/label_wizard_views.xml",
    ],
    "assets": {},
    "installable": True,
    "application": False,
}


