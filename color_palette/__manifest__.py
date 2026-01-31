{
    "name": "Color Palette",
    "version": "1.0",
    "category": "Custom",
    "depends": ["base"],
    "data": [
        "security/ir.model.access.csv",
        "views/menu.xml",
        "views/dashboard_view.xml",      
        "views/tournament_views.xml",     
        "views/color_views.xml",
        "data/demo_data.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "color_palette/static/src/css/color_palette.css",
            "color_palette/static/src/css/dashboard.css",
        ],
    },
    "installable": True,
    "application": True,
}