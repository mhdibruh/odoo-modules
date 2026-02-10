{
    "name": "Sapress Facturation",
    "version": "16.0.1.0.0",
    "category": "Sales",
    "summary": "Sapress Bons reconciliation helper with XLSX structure",
    "author": "mhd",
    "license": "LGPL-3",
    "depends": ["base", "sale", "account", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_sequence_data.xml",
        "views/sapress_bon_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "sapress_facturation/static/src/css/sapress_bon_style.css",
            "sapress_facturation/static/src/js/sapress_bon_sync.js",
        ],
    },
    "installable": True,
    "application": True,
    "post_init_hook": "post_init_hook",
}
