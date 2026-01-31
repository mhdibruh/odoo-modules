# -*- coding: utf-8 -*-
# Part of Softhealer Technologies.
{
    "name": "contact_management",
    "author": "test",
    "website": "http://www.test.com",
    "support": "support@test.com",
    "license": "OPL-1",
    "category": "Productivity",
    "summary": "Manage contact",

    "description": """Manage contact""",

    "version": "16.0.2",
    "depends": [
        "contacts",
    ],
    "application": True,
    "data": [
        "security/ir.model.access.csv",
        "views/res_partner_views.xml",
    ],
    "images": ["static/description/background.png"],
    "auto_install": False,
    "installable": True,
    "price": 20,
    "currency": "EUR"
}
