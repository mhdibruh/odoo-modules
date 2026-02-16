{
    "name": "Stock Sécurité - Gestion des Réassorts",
    "version": "16.0.1.0.0",
    "category": "Inventory",
    "summary": "Gestion du stock sécurité pour bloquer/limiter les réassorts depuis le dépôt",
    "description": """
        Module de gestion du stock sécurité pour les règles de réassort.
        
        Fonctionnalités :
        - Ajout d'un champ "Stock Sécurité" sur les règles de réassort
        - Blocage ou limitation automatique des réassorts vers les magasins
          si le stock libre du dépôt (stock disponible - stock sécurité) est insuffisant
        - Deux modes configurables : Blocage Total ou Limitation selon stock libre
        - Compatible avec la logique Min/Max standard d'Odoo
    """,
    "author": "MHD",
    "depends": ["stock"],
    "data": [
        "views/stock_warehouse_orderpoint_views.xml",
        "views/stock_warehouse_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
    "license": "LGPL-3",
}


