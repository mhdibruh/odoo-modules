# -*- coding: utf-8 -*-
{
    'name': 'Ultimate Dashboard',
    'version': '16.0.1.0.0',
    'category': 'Business Intelligence',
    'summary': 'Comprehensive dashboard with KPIs, charts, and data tables',
    'description': """
        Ultimate Dashboard Module
        ========================
        A comprehensive dashboard module featuring:
        - Multiple KPI tile layouts
        - Various chart types (Bar, Line, Pie, Doughnut, Area, Funnel, etc.)
        - Interactive data tables
        - Responsive design
        - Real-time data updates
        - Customizable widgets
    """,
    'author': 'mhd',
    'website': 'https://www.moulweb.com',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'web',
        'sale',
    ],
    'data': [
        'security/security_groups.xml',
        'security/ir.model.access.csv',
        'data/dashboard_data.xml',
        'views/dashboard_views.xml',
        'views/dashboard_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'ult_dashboard_module/static/src/css/dashboard_styles.css',
            'ult_dashboard_module/static/src/css/dashboard_responsive.css',
            'ult_dashboard_module/static/src/css/users_dashboard.css',
            'ult_dashboard_module/static/src/css/customer_analytics.css',
            'ult_dashboard_module/static/src/xml/dashboard_templates.xml',
            # Chart.js loaded lazily when needed, not blocking initial render
            'ult_dashboard_module/static/src/js/dashboard_utils.js',
            'ult_dashboard_module/static/src/js/dashboard_charts.js',
            'ult_dashboard_module/static/src/js/dashboard_tables.js',
            'ult_dashboard_module/static/src/js/sales_pos_kpi_widget.js',
            'ult_dashboard_module/static/src/js/margins_kpi_widget.js',
            'ult_dashboard_module/static/src/js/pricelist_control_widget.js',
            'ult_dashboard_module/static/src/js/cash_payments_widget.js',
            'ult_dashboard_module/static/src/js/system_health_widget.js',
            'ult_dashboard_module/static/src/js/products_dashboard.js',
            'ult_dashboard_module/static/src/js/orders_dashboard.js',
            'ult_dashboard_module/static/src/js/advanced_search_panel.js',
            'ult_dashboard_module/static/src/js/session_logs_search.js',
            'ult_dashboard_module/static/src/js/pos_sessions_search.js',
            'ult_dashboard_module/static/src/js/global_search_bar.js',
            'ult_dashboard_module/static/src/js/date_range_filter.js',
            'ult_dashboard_module/static/src/js/export_utils.js',
            'ult_dashboard_module/static/src/js/dashboard_controls.js',
            'ult_dashboard_module/static/src/js/notifications_center.js',
            'ult_dashboard_module/static/src/js/quick_actions_panel.js',
            'ult_dashboard_module/static/src/js/inventory_dashboard.js',
            'ult_dashboard_module/static/src/js/customer_analytics_dashboard.js',
            'ult_dashboard_module/static/src/js/users_dashboard.js',
            'ult_dashboard_module/static/src/js/dashboard_controller.js',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}