# -*- coding: utf-8 -*-
{
    'name': 'Stock produit par entrepôt',
    'version': '16.0.1.0.0',
    'category': 'Inventory',
    'summary': 'Afficher le stock des produits par entrepôt',
    'description': """
        Ce module ajoute un bouton sur les fiches article (modèles et variantes)
        qui ouvre une fenêtre avec la liste des entrepôts et le stock de l'article
        dans chaque entrepôt. Si la quantité est supérieure à 5, la valeur affichée
        est "5+", sinon la quantité exacte est affichée.
    """,
    'author': 'mhd',
    'depends': ['stock'],
    'data': [
        'security/ir.model.access.csv',
        'views/product_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}