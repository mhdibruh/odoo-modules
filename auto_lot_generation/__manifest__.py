# -*- coding: utf-8 -*-
{
    "name": "Auto Lot/Serial Generation",
    "version": "16.0.1.0.0",
    "category": "Inventory/Inventory",
    "summary": "Automatically generate lot/serial numbers during reception",
    "description": """
        This module automatically generates lot/serial numbers for products
        during stock reception (incoming moves) when they don't already have
        lot/serial numbers assigned.
    """,
    "author": "mhd",
    "depends": ["stock"],
    "data": [
        "views/stock_picking_views.xml",
    ],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}