# -*- coding: utf-8 -*-
{
    "name": "Internal Warehouse Transferv3",
    "version": "16.0.0.0.0",
    "category": "Inventory",
    "summary": "Manage internal warehouse transfers",
    "description": """
        Internal Warehouse Transfer Module
        =========================
        
        This module allows you to manage internal warehouse transfers with:
        * Full traceability by lot/serial number
        * Automatic validation rules
    """,
    "author": "mhd",
    "license": "LGPL-3",
    "depends": [
        "base",
        "product",
        "stock",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_sequence_data.xml",
        "data/inter_warehouse_cron.xml",
        "views/inter_warehouse_transfer_views.xml",
    ],
    "images": [
        "static/src/image.png",
    ],
    "assets": {
        "web.assets_backend": [
            "inter_warehouse_transfert/static/src/js/warehouse_transfer_kanban_controller.js",
            "inter_warehouse_transfert/static/src/css/warehouse_transfer_kanban.css",
    ],
    },
    "installable": True,
    "application": True, 
    "auto_install": False,
}