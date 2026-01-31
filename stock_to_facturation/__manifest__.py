# -*- coding: utf-8 -*-
{
    "name": "DB to DB Purchase Transfer",
    "version": "16.0.1.0.0",
    "category": "Purchases",
    "summary": "Transfer Purchase Orders between Odoo databases via XML-RPC",
    "description": """
DB to DB Purchase Order Transfer
================================

This module allows you to send confirmed Purchase Orders to external Odoo databases
for invoicing and taxes, without creating Sale Orders.

Features:
---------
* Send PO to external database via XML-RPC
* Exact copy: same vendor, products, prices, taxes, quantities
* No Sale Order creation
* No margin applied
* Automatic partner/product/tax mapping and creation
* Optimized for high volume (70,000+ lines)
* Batch processing with caching
* Secure: API token authentication, localhost only

Configuration:
--------------
1. Go to Settings > Technical > DB Connections
2. Create a new connection with target DB URL, database name, and credentials
3. Test the connection
4. On any confirmed Purchase Order, click "Send to External DB"

Security:
---------
* API token authentication (not password)
* Recommended: localhost connections only
* Service user with minimal ACLs in target DB

Technical Notes:
----------------
* Uses XML-RPC for communication
* Partner mapping: VAT → name+email → create
* Product mapping: barcode → default_code → create
* Tax mapping: name+amount+type → create
    """,
    "author": "mhd",
    "license": "LGPL-3",
    "depends": ["product", "purchase", "sale", "account", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "views/db2db_connection_view.xml",
        "views/db2db_company_selector_view.xml",
        "views/inter_company_purchase_db2db_wizard_view.xml",
        "views/purchase_order_view.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "stock_to_facturation/static/src/js/close_wizard_notification.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
