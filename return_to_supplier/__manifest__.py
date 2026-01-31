# -*- coding: utf-8 -*-
{
    "name": "Return To Supplier",
    "app_version": "2.0.0.0.0",
    "version": "16.0.0.0.0",
    "category": "Inventory",
    "summary": "Manage returns to suppliers with lot/serial traceability",
    "description": """
        Return to Supplier Module
        =========================
        
        This module allows you to manage returns to suppliers with:
        * Full traceability by lot/serial number
        * Automatic validation rules
        * Integration with Purchase, Stock, and Accounting
        * Support for refunds, exchanges, and repairs
        * Complete workflow management
    """,
    "author": "mhd",
    "license": "LGPL-3",
    "depends": [
        "base",
        "product",
        "purchase",
        "stock",
        "account",
        "mail",
    ],
    "data": [
        "security/return_supplier_security.xml",
        "security/ir.model.access.csv",
        "data/return_supplier_data.xml",
        "views/return_supplier_views.xml",
        "data/return_supplier_menu.xml",
    ],
    "installable": True,
    "application": True,
    "auto_install": False,
}