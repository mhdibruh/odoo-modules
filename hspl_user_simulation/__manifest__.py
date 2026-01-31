# Copyright 2018, 2024 Heliconia Solutions Pvt Ltd (https://heliconia.io)


{
    "name": "User Simulation",
    "summary": """
        User simulation For admin Who can login to any user
        from this module using smart button on upper right corner.
    """,
    "author": "Heliconia Solutions Pvt. Ltd.",
    "website": "https://heliconia.io",
    "category": "Tools",
    "version": "16.0.2.1.0",
    "license": "OPL-1",
    "price": 5.00,
    "currency": "EUR",
    "depends": ["base", "web"],
    "data": [
        "security/groups.xml",
        "security/ir.model.access.csv",
        "wizard/user_simulation_wizard_view.xml",
    ],
    "images": ["static/description/heliconia_odoo_user_simulation.gif"],
    "assets": {
        "web.assets_backend": [
            "hspl_user_simulation/static/src/js/user_simulation.esm.js",
            "hspl_user_simulation/static/src/xml/widget.xml",
        ],
    },
}
