# -*- coding: utf-8 -*-

from odoo import models, fields, api
from datetime import datetime, timedelta
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT
import logging

_logger = logging.getLogger(__name__)


class SalesPosKPI(models.Model):
    """
    Read-only model for Sales & POS KPIs
    Uses SQL views for performance - NO ORM loops
    """
    _name = 'sales.pos.kpi'
    _description = 'Sales & POS KPI (Read-only)'
    _auto = False  # Read-only model based on SQL view
    _order = 'date desc'

    date = fields.Date(string='Date', readonly=True)
    today_sales_amount = fields.Float(string='Today Sales Amount', readonly=True)
    today_sales_orders = fields.Integer(string='Today Sales Orders', readonly=True)
    pos_sales_amount = fields.Float(string='POS Sales Amount', readonly=True)
    pos_sales_orders = fields.Integer(string='POS Sales Orders', readonly=True)
    backend_sales_amount = fields.Float(string='Backend Sales Amount', readonly=True)
    backend_sales_orders = fields.Integer(string='Backend Sales Orders', readonly=True)
    average_basket_value = fields.Float(string='Average Basket Value', readonly=True)
    conversion_rate = fields.Float(string='Conversion Rate %', readonly=True)
    refunds_amount = fields.Float(string='Refunds Amount', readonly=True)
    refunds_count = fields.Integer(string='Refunds Count', readonly=True)
    returns_amount = fields.Float(string='Returns Amount', readonly=True)
    returns_count = fields.Integer(string='Returns Count', readonly=True)

    def init(self):
        """Create SQL view for Sales & POS KPIs"""
        # Drop existing view if it exists (to handle schema changes)
        try:
            self._cr.execute("DROP VIEW IF EXISTS sales_pos_kpi CASCADE;")
        except:
            pass
        
        # Check if pos_order table exists
        try:
            self._cr.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = 'pos_order'
                )
            """)
            has_pos = self._cr.fetchone()[0]
        except:
            has_pos = False
        
        if has_pos:
            # With POS support - query sale orders and POS orders separately, then combine
            # Note: Using move_type for Odoo 16 (not type)
            self._cr.execute("""
                DROP VIEW IF EXISTS sales_pos_kpi CASCADE;
                CREATE VIEW sales_pos_kpi AS (
                    WITH sale_data AS (
                        SELECT 
                            DATE(so.date_order) as date,
                            SUM(CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                                AND so.state IN ('sale', 'done') THEN so.amount_total ELSE 0 END) as today_sales_amount,
                            COUNT(DISTINCT CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                                AND so.state IN ('sale', 'done') THEN so.id END) as today_sales_orders,
                            SUM(CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                                AND so.state IN ('sale', 'done') THEN so.amount_total ELSE 0 END) as backend_sales_amount,
                            COUNT(DISTINCT CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                                AND so.state IN ('sale', 'done') THEN so.id END) as backend_sales_orders
                        FROM sale_order so
                        WHERE so.date_order >= CURRENT_DATE - INTERVAL '30 days'
                        GROUP BY DATE(so.date_order)
                    ),
                    pos_data AS (
                        SELECT 
                            DATE(po.date_order) as date,
                            SUM(CASE WHEN DATE(po.date_order) = CURRENT_DATE THEN po.amount_total ELSE 0 END) as pos_sales_amount,
                            COUNT(DISTINCT CASE WHEN DATE(po.date_order) = CURRENT_DATE THEN po.id END) as pos_sales_orders
                        FROM pos_order po
                        WHERE po.date_order >= CURRENT_DATE - INTERVAL '30 days'
                        GROUP BY DATE(po.date_order)
                    ),
                    refund_data AS (
                        SELECT 
                            DATE(am.date) as date,
                            SUM(CASE WHEN DATE(am.date) = CURRENT_DATE 
                                AND am.move_type = 'out_refund' THEN ABS(am.amount_total) ELSE 0 END) as refunds_amount,
                            COUNT(DISTINCT CASE WHEN DATE(am.date) = CURRENT_DATE 
                                AND am.move_type = 'out_refund' THEN am.id END) as refunds_count
                        FROM account_move am
                        WHERE am.date >= CURRENT_DATE - INTERVAL '30 days'
                            AND am.move_type = 'out_refund'
                        GROUP BY DATE(am.date)
                    ),
                    all_dates AS (
                        SELECT DISTINCT date FROM sale_data
                        UNION
                        SELECT DISTINCT date FROM pos_data
                        UNION
                        SELECT DISTINCT date FROM refund_data
                    )
                    SELECT 
                        row_number() OVER () as id,
                        ad.date,
                        COALESCE(sd.today_sales_amount, 0) + COALESCE(pd.pos_sales_amount, 0) as today_sales_amount,
                        COALESCE(sd.today_sales_orders, 0) + COALESCE(pd.pos_sales_orders, 0) as today_sales_orders,
                        COALESCE(pd.pos_sales_amount, 0) as pos_sales_amount,
                        COALESCE(pd.pos_sales_orders, 0) as pos_sales_orders,
                        COALESCE(sd.backend_sales_amount, 0) as backend_sales_amount,
                        COALESCE(sd.backend_sales_orders, 0) as backend_sales_orders,
                        CASE 
                            WHEN (COALESCE(sd.today_sales_orders, 0) + COALESCE(pd.pos_sales_orders, 0)) > 0
                            THEN (COALESCE(sd.today_sales_amount, 0) + COALESCE(pd.pos_sales_amount, 0)) / 
                                NULLIF((COALESCE(sd.today_sales_orders, 0) + COALESCE(pd.pos_sales_orders, 0)), 0)
                            ELSE 0
                        END as average_basket_value,
                        0.0 as conversion_rate,
                        COALESCE(rd.refunds_amount, 0) as refunds_amount,
                        COALESCE(rd.refunds_count, 0) as refunds_count,
                        0.0 as returns_amount,
                        0 as returns_count
                    FROM all_dates ad
                    LEFT JOIN sale_data sd ON sd.date = ad.date
                    LEFT JOIN pos_data pd ON pd.date = ad.date
                    LEFT JOIN refund_data rd ON rd.date = ad.date
                    ORDER BY ad.date DESC
                )
            """)
        else:
            # Without POS support - simpler query
            # Note: Using move_type for Odoo 16 (not type)
            self._cr.execute("""
                DROP VIEW IF EXISTS sales_pos_kpi CASCADE;
                CREATE VIEW sales_pos_kpi AS (
                    SELECT 
                        row_number() OVER () as id,
                        DATE(so.date_order) as date,
                        -- Today Sales
                        COALESCE(SUM(CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                            AND so.state IN ('sale', 'done') THEN so.amount_total ELSE 0 END), 0) as today_sales_amount,
                        COUNT(DISTINCT CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                            AND so.state IN ('sale', 'done') THEN so.id END) as today_sales_orders,
                        -- POS Sales (0 if no POS)
                        0.0 as pos_sales_amount,
                        0 as pos_sales_orders,
                        -- Backend Sales
                        COALESCE(SUM(CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                            AND so.state IN ('sale', 'done') THEN so.amount_total ELSE 0 END), 0) as backend_sales_amount,
                        COUNT(DISTINCT CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                            AND so.state IN ('sale', 'done') THEN so.id END) as backend_sales_orders,
                        -- Average Basket Value
                        CASE 
                            WHEN COUNT(DISTINCT CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                                AND so.state IN ('sale', 'done') THEN so.id END) > 0
                            THEN COALESCE(SUM(CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                                AND so.state IN ('sale', 'done') THEN so.amount_total ELSE 0 END), 0) / 
                                NULLIF(COUNT(DISTINCT CASE WHEN DATE(so.date_order) = CURRENT_DATE 
                                    AND so.state IN ('sale', 'done') THEN so.id END), 0)
                            ELSE 0
                        END as average_basket_value,
                        -- Conversion Rate
                        0.0 as conversion_rate,
                        -- Refunds
                        COALESCE(SUM(CASE WHEN r.move_type = 'out_refund' 
                            AND DATE(r.date) = CURRENT_DATE THEN ABS(r.amount_total) ELSE 0 END), 0) as refunds_amount,
                        COUNT(DISTINCT CASE WHEN r.move_type = 'out_refund' 
                            AND DATE(r.date) = CURRENT_DATE THEN r.id END) as refunds_count,
                        -- Returns
                        0.0 as returns_amount,
                        0 as returns_count
                    FROM sale_order so
                    LEFT JOIN account_move r ON r.invoice_origin = so.name AND r.move_type = 'out_refund'
                    WHERE so.date_order >= CURRENT_DATE - INTERVAL '30 days'
                    GROUP BY DATE(so.date_order)
                    ORDER BY DATE(so.date_order) DESC
                )
            """)


class PosSessionAlert(models.Model):
    """
    Alerts for POS sessions
    """
    _name = 'pos.session.alert'
    _description = 'POS Session Alert'
    _order = 'severity desc, create_date desc'

    name = fields.Char(string='Alert Name', required=True)
    session_id = fields.Many2one('pos.session', string='POS Session', required=False, ondelete='cascade')
    alert_type = fields.Selection([
        ('session_too_long', 'Session Opened Too Long'),
        ('abnormal_discount', 'Abnormal Discount'),
        ('refund_spike', 'Refund Spike'),
        ('cash_difference', 'Cash Difference'),
        ('large_override', 'Large Manual Price Override'),
        ('refund_no_manager', 'Refund Without Manager'),
    ], string='Alert Type', required=True)
    severity = fields.Selection([
        ('critical', 'Critical'),
        ('warning', 'Warning'),
        ('info', 'Info'),
    ], string='Severity', default='warning')
    message = fields.Text(string='Message')
    is_resolved = fields.Boolean(string='Resolved', default=False)
    resolved_by = fields.Many2one('res.users', string='Resolved By')
    resolved_date = fields.Datetime(string='Resolved Date')

    def check_alerts(self):
        """Check and create alerts for POS sessions"""
        alerts = self.env['pos.session.alert']
        
        # Check if pos.session model exists
        if 'pos.session' not in self.env:
            return alerts
        
        # Check for sessions opened too long (> 12 hours)
        try:
            long_sessions = self.env['pos.session'].search([
                ('state', '=', 'opened'),
                ('start_at', '<', fields.Datetime.now() - timedelta(hours=12))
            ])
        except:
            return alerts
        for session in long_sessions:
            existing = self.search([
                ('session_id', '=', session.id),
                ('alert_type', '=', 'session_too_long'),
                ('is_resolved', '=', False)
            ])
            if not existing:
                alerts.create({
                    'name': f'Session {session.name} opened too long',
                    'session_id': session.id,
                    'alert_type': 'session_too_long',
                    'severity': 'warning',
                    'message': f'POS session {session.name} has been open for more than 12 hours.'
                })
        
        # Check for cash differences
        try:
            sessions_with_cash_diff = self.env['pos.session'].search([
                ('state', '=', 'opened'),
                ('cash_register_balance_end', '!=', False)
            ])
        except:
            return alerts
        for session in sessions_with_cash_diff:
            difference = abs(session.cash_register_balance_end - session.cash_register_balance_start)
            if difference > 100:  # Threshold
                existing = self.search([
                    ('session_id', '=', session.id),
                    ('alert_type', '=', 'cash_difference'),
                    ('is_resolved', '=', False)
                ])
                if not existing:
                    alerts.create({
                        'name': f'Cash difference in {session.name}',
                        'session_id': session.id,
                        'alert_type': 'cash_difference',
                        'severity': 'critical',
                        'message': f'Cash difference of ${difference:.2f} detected in session {session.name}.'
                    })
        
        return alerts


class MarginKPI(models.Model):
    """
    Margin KPIs - Read-only model
    """
    _name = 'margin.kpi'
    _description = 'Margin KPI (Read-only)'
    _auto = False

    date = fields.Date(string='Date', readonly=True)
    category_id = fields.Many2one('product.category', string='Category', readonly=True)
    # brand_id commented out - requires product.brand module
    # brand_id = fields.Many2one('product.brand', string='Brand', readonly=True)
    product_id = fields.Many2one('product.product', string='Product', readonly=True)
    sales_amount = fields.Float(string='Sales Amount', readonly=True)
    cost_amount = fields.Float(string='Cost Amount', readonly=True)
    margin_amount = fields.Float(string='Margin Amount', readonly=True)
    margin_percent = fields.Float(string='Margin %', readonly=True)

    def init(self):
        """Create SQL view for Margin KPIs"""
        # Drop existing view if it exists
        try:
            self._cr.execute("DROP VIEW IF EXISTS margin_kpi CASCADE;")
        except:
            pass
        
        # Check if standard_price column exists in product_template
        # In Odoo, standard_price should exist, but we check to be safe
        has_standard_price = False
        try:
            self._cr.execute("""
                SELECT EXISTS (
                    SELECT 1 
                    FROM information_schema.columns 
                    WHERE table_schema = 'public'
                    AND table_name = 'product_template' 
                    AND column_name = 'standard_price'
                )
            """)
            result = self._cr.fetchone()
            has_standard_price = result[0] if result else False
        except Exception as e:
            _logger.warning("Could not check for standard_price column: %s", str(e))
            has_standard_price = False
        
        if has_standard_price:
            # Use standard_price from product_template
            try:
                self._cr.execute("""
                    CREATE VIEW margin_kpi AS (
                        SELECT 
                            row_number() OVER () as id,
                            DATE(so.date_order) as date,
                            pt.categ_id as category_id,
                            NULL::integer as brand_id,  -- Would need product.brand module
                            sol.product_id,
                            SUM(sol.price_subtotal) as sales_amount,
                            SUM(sol.product_uom_qty * COALESCE(pt.standard_price, 0)) as cost_amount,
                            SUM(sol.price_subtotal - (sol.product_uom_qty * COALESCE(pt.standard_price, 0))) as margin_amount,
                            CASE 
                                WHEN SUM(sol.price_subtotal) > 0 
                                THEN (SUM(sol.price_subtotal - (sol.product_uom_qty * COALESCE(pt.standard_price, 0))) / SUM(sol.price_subtotal)) * 100
                                ELSE 0
                            END as margin_percent
                        FROM sale_order_line sol
                        JOIN sale_order so ON so.id = sol.order_id
                        JOIN product_product pp ON pp.id = sol.product_id
                        JOIN product_template pt ON pt.id = pp.product_tmpl_id
                        WHERE so.state IN ('sale', 'done')
                            AND DATE(so.date_order) >= CURRENT_DATE - INTERVAL '90 days'
                        GROUP BY DATE(so.date_order), pt.categ_id, sol.product_id
                        ORDER BY DATE(so.date_order) DESC
                    )
                """)
            except Exception as e:
                _logger.warning("Failed to create margin_kpi view with standard_price: %s. Using fallback.", str(e))
                has_standard_price = False
        
        if not has_standard_price:
            # Fallback: cost is 0, margin = sales
            _logger.warning("standard_price column not found in product_template. Using 0 as cost for margin calculation.")
            self._cr.execute("""
                CREATE VIEW margin_kpi AS (
                    SELECT 
                        row_number() OVER () as id,
                        DATE(so.date_order) as date,
                        pt.categ_id as category_id,
                        NULL::integer as brand_id,  -- Would need product.brand module
                        sol.product_id,
                        SUM(sol.price_subtotal) as sales_amount,
                        0.0 as cost_amount,
                        SUM(sol.price_subtotal) as margin_amount,
                        100.0 as margin_percent
                    FROM sale_order_line sol
                    JOIN sale_order so ON so.id = sol.order_id
                    JOIN product_product pp ON pp.id = sol.product_id
                    JOIN product_template pt ON pt.id = pp.product_tmpl_id
                    WHERE so.state IN ('sale', 'done')
                        AND DATE(so.date_order) >= CURRENT_DATE - INTERVAL '90 days'
                    GROUP BY DATE(so.date_order), pt.categ_id, sol.product_id
                    ORDER BY DATE(so.date_order) DESC
                )
            """)