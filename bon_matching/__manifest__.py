# -*- coding: utf-8 -*-
{
    'name': 'Bon Matching',
    'version': '16.0.1.0.0',
    'category': 'Sales',
    'summary': 'Match sales orders with external BON references from Excel files',
    'description': """
        Bon Matching Module
        ===================
        * Display sales orders grouped by BON
        * Import Excel files with external references
        * Auto-match based on external reference
        * Split-screen view for easy comparison
    """,
    'author': 'Your Company',
    'website': 'https://www.yourcompany.com',
    'depends': ['base', 'sale_management'],
    'data': [
        'security/ir.model.access.csv',
        'views/bon_matching_views.xml',
        'views/menu_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
