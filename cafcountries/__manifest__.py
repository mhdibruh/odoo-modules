{
    'name': 'CAF Countries',
    'version': '1.0',
    'summary': 'CAF 2025 participating countries management',
    'category': 'Custom',  # Sales, Accounting, Inventory, etc.
    'author': ' mhd ',
    'website': 'https://ultracity.com',
    'depends': ['base', 'product'],  # Requires product for my.module.line
    'data': [
        'security/ir.model.access.csv',
        'security/security_rules.xml',
        'views/caf_country_views.xml',
        'views/report_my_model.xml',
        'data/data.xml',
    ],
    'demo': [
        'data/demo_data.xml',
    ],
    'installable': True,
    'application': True,  # Shows in Apps list
    'auto_install': False,
    'license': 'LGPL-3',
    'images': [
    'static/description/icon.png',
    ],
}