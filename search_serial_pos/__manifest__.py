{
    "name": "POS Scan Serial & Barcode",
    "version": "16.0.1.0.0",
    "category": "Point of Sale",
    "summary": "Scan barcode or lot/serial number directly in POS",
    "author": "mhd",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "stock"],
    "assets": {
        "point_of_sale.assets": [
            "search_serial_pos/static/src/js/scan_serial_barcode.js",
        ],
    },
    "installable": True,
    "application": False,
}
