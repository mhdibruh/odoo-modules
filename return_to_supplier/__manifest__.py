# -*- coding: utf-8 -*-
{
    "name": "Retour Fournisseur",
    "app_version": "2.0.0.0.0",
    "version": "16.0.0.0.0",
    "category": "Inventory",
    "summary": "Gérer les retours fournisseurs avec traçabilité lot/série",
    "description": """
        Module Retour Fournisseur
        =========================
        
        Ce module vous permet de gérer les retours fournisseurs avec :
        * Traçabilité complète par lot/numéro de série
        * Règles de validation automatiques
        * Intégration avec Achat, Stock et Comptabilité
        * Support pour avoirs, échanges et réparations
        * Gestion complète du workflow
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