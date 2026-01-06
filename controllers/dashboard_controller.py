# -*- coding: utf-8 -*-

import json
import logging
from datetime import timedelta
from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class DashboardController(http.Controller):

    @http.route('/dashboard/get_chart_data', type='json', auth='user', methods=['POST'])
    def get_chart_data(self, widget_id=None, **kwargs):
        """Get chart data for a widget"""
        try:
            widget = request.env['dashboard.widget'].browse(widget_id)
            if not widget.exists():
                return {'error': 'Widget not found'}
            
            if widget.chart_type and widget.model_id:
                model = request.env[widget.model_id.model]
                domain = eval(widget.domain) if isinstance(widget.domain, str) else widget.domain
                records = model.search(domain, limit=10000)  # Optimized limit
                
                # Generate chart data based on chart type
                data = self._generate_chart_data(widget, records)
                return {'success': True, 'data': data}
            
            return {'error': 'Invalid widget configuration'}
        except Exception as e:
            _logger.error("Error getting chart data: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/get_table_data', type='json', auth='user', methods=['POST'])
    def get_table_data(self, widget_id=None, **kwargs):
        """Get table data for a widget"""
        try:
            widget = request.env['dashboard.widget'].browse(widget_id)
            if not widget.exists():
                return {'error': 'Widget not found'}
            
            if widget.table_model:
                model = request.env[widget.table_model]
                domain = eval(widget.table_domain) if isinstance(widget.table_domain, str) else []
                fields_list = eval(widget.table_fields) if isinstance(widget.table_fields, str) else []
                
                records = model.search(domain, limit=4000)  # Optimized limit
                
                data = []
                for record in records:
                    row = {}
                    for field_name in fields_list:
                        if field_name in model._fields:
                            row[field_name] = record[field_name]
                    data.append(row)
                
                return {'success': True, 'data': data}
            
            return {'error': 'Invalid widget configuration'}
        except Exception as e:
            _logger.error("Error getting table data: %s", str(e))
            return {'error': str(e)}

    def _generate_chart_data(self, widget, records):
        """Generate chart data based on widget configuration"""
        if not records:
            return {'labels': [], 'datasets': []}
        
        # Simple implementation - can be extended based on specific needs
        model = records._name
        fields_list = records._fields
        
        # Get first numeric field for values
        numeric_field = None
        for field_name, field in fields_list.items():
            if field.type in ('float', 'integer', 'monetary') and field_name != 'id':
                numeric_field = field_name
                break
        
        if not numeric_field:
            return {'labels': [], 'datasets': []}
        
        # Group data if needed
        data = []
        labels = []
        
        if widget.chart_type in ('pie', 'doughnut', 'semi_circle_pie', 'polar'):
            # For pie charts, group by a category field
            category_field = None
            for field_name, field in fields_list.items():
                if field.type in ('many2one', 'char', 'selection') and field_name != 'id':
                    category_field = field_name
                    break
            
            if category_field:
                grouped = {}
                for record in records:
                    key = record[category_field].name if hasattr(record[category_field], 'name') else str(record[category_field])
                    if key not in grouped:
                        grouped[key] = 0
                    grouped[key] += record[numeric_field] or 0
                
                labels = list(grouped.keys())
                data = list(grouped.values())
            else:
                labels = [f'Item {i+1}' for i in range(min(10, len(records)))]
                data = [r[numeric_field] or 0 for r in records[:10]]
        else:
            # For line/bar charts, use records directly
            labels = [f'Item {i+1}' for i in range(min(20, len(records)))]
            data = [r[numeric_field] or 0 for r in records[:20]]
        
        return {
            'labels': labels,
            'datasets': [{
                'label': widget.name,
                'data': data,
                'backgroundColor': self._get_chart_colors(widget.chart_type, len(data)),
            }]
        }

    def _get_chart_colors(self, chart_type, count):
        """Get color palette for charts"""
        colors = [
            'rgba(54, 162, 235, 0.8)',
            'rgba(255, 99, 132, 0.8)',
            'rgba(75, 192, 192, 0.8)',
            'rgba(255, 206, 86, 0.8)',
            'rgba(153, 102, 255, 0.8)',
            'rgba(255, 159, 64, 0.8)',
            'rgba(199, 199, 199, 0.8)',
            'rgba(83, 102, 255, 0.8)',
            'rgba(255, 99, 255, 0.8)',
            'rgba(99, 255, 132, 0.8)',
        ]
        return colors * ((count // len(colors)) + 1)

    @http.route('/dashboard/get_sales_pos_kpis', type='json', auth='user', methods=['POST'])
    def get_sales_pos_kpis(self, **kwargs):
        """Get real-time Sales & POS KPIs"""
        try:
            from datetime import date
            today = date.today()
            
            # Get today's KPI from SQL view (use sudo() for read-only models)
            kpi = request.env['sales.pos.kpi'].sudo().search([('date', '=', today)], limit=1)
            
            if not kpi:
                # Fallback calculation if view doesn't exist yet
                return self._calculate_kpis_fallback(today)
            
            # Get active POS sessions (if POS module is installed)
            pos_sessions = []
            try:
                if 'pos.session' in request.env:
                    pos_sessions = request.env['pos.session'].search([
                        ('state', '=', 'opened')
                    ])
            except:
                pass
            
            # Get alerts (use sudo() for read-only access)
            alerts = request.env['pos.session.alert'].sudo().search([
                ('is_resolved', '=', False)
            ], order='severity desc, create_date desc', limit=10)
            
            return {
                'success': True,
                'data': {
                    'today_sales_amount': kpi.today_sales_amount,
                    'today_sales_orders': kpi.today_sales_orders,
                    'pos_sales_amount': kpi.pos_sales_amount,
                    'pos_sales_orders': kpi.pos_sales_orders,
                    'backend_sales_amount': kpi.backend_sales_amount,
                    'backend_sales_orders': kpi.backend_sales_orders,
                    'average_basket_value': kpi.average_basket_value,
                    'conversion_rate': kpi.conversion_rate,
                    'refunds_amount': kpi.refunds_amount,
                    'refunds_count': kpi.refunds_count,
                    'active_pos_sessions': [{
                        'id': s.id,
                        'name': s.name,
                        'config_id': s.config_id.id,
                        'config_name': s.config_id.name,
                        'user_id': s.user_id.id,
                        'user_name': s.user_id.name,
                        'start_at': s.start_at.isoformat() if s.start_at else None,
                    } for s in pos_sessions],
                    'alerts': [{
                        'id': a.id,
                        'name': a.name,
                        'alert_type': a.alert_type,
                        'severity': a.severity,
                        'message': a.message,
                        'session_id': a.session_id.id if a.session_id else None,
                        'session_name': a.session_id.name if a.session_id else None,
                    } for a in alerts],
                }
            }
        except Exception as e:
            _logger.error("Error getting Sales & POS KPIs: %s", str(e))
            return {'error': str(e)}

    def _calculate_kpis_fallback(self, today):
        """Optimized fallback KPI calculation using read_group - handles large datasets efficiently"""
        try:
            date_from = today.strftime('%Y-%m-%d 00:00:00')
            date_to = (today + timedelta(days=1)).strftime('%Y-%m-%d 00:00:00')
            
            # Use read_group for efficient aggregation (single query instead of loading all records)
            today_sales_groups = request.env['sale.order'].sudo().read_group(
                domain=[
                    ('date_order', '>=', date_from),
                    ('date_order', '<', date_to),
                    ('state', 'in', ['sale', 'done'])
                ],
                fields=['amount_total:sum'],
                groupby=[]  # Aggregate all matching records
            )
            
            today_sales_amount = today_sales_groups[0].get('amount_total', 0) if today_sales_groups else 0
            today_sales_orders = today_sales_groups[0].get('__count', 0) if today_sales_groups else 0
            
            # POS sales (if point_of_sale module available) - also using read_group
            pos_sales_amount = 0
            pos_sales_orders = 0
            try:
                if 'pos.order' in request.env:
                    pos_groups = request.env['pos.order'].sudo().read_group(
                        domain=[
                            ('date_order', '>=', date_from),
                            ('date_order', '<', date_to),
                        ],
                        fields=['amount_total:sum'],
                        groupby=[]
                    )
                    pos_sales_amount = pos_groups[0].get('amount_total', 0) if pos_groups else 0
                    pos_sales_orders = pos_groups[0].get('__count', 0) if pos_groups else 0
            except:
                pass
            
            # Backend sales
            backend_sales_amount = today_sales_amount - pos_sales_amount
            backend_sales_orders = today_sales_orders - pos_sales_orders
            
            # Average basket
            avg_basket = today_sales_amount / today_sales_orders if today_sales_orders > 0 else 0
            
            # Refunds (Odoo 16 uses move_type instead of type) - using read_group
            refund_groups = request.env['account.move'].sudo().read_group(
                domain=[
                    ('move_type', '=', 'out_refund'),
                    ('date', '=', today),
                    ('state', '!=', 'cancel')
                ],
                fields=['amount_total:sum'],
                groupby=[]
            )
            refunds_amount = abs(refund_groups[0].get('amount_total', 0)) if refund_groups else 0
            refunds_count = refund_groups[0].get('__count', 0) if refund_groups else 0
            
            return {
                'success': True,
                'data': {
                    'today_sales_amount': today_sales_amount,
                    'today_sales_orders': today_sales_orders,
                    'pos_sales_amount': pos_sales_amount,
                    'pos_sales_orders': pos_sales_orders,
                    'backend_sales_amount': backend_sales_amount,
                    'backend_sales_orders': backend_sales_orders,
                    'average_basket_value': avg_basket,
                    'conversion_rate': 0.0,
                    'refunds_amount': refunds_amount,
                    'refunds_count': refunds_count,
                    'active_pos_sessions': [],
                    'alerts': [],
                }
            }
        except Exception as e:
            _logger.error("Error in optimized fallback KPI calculation: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/get_margin_kpis', type='json', auth='user', methods=['POST'])
    def get_margin_kpis(self, period='today', **kwargs):
        """Get margin KPIs"""
        try:
            from datetime import date, timedelta
            today = date.today()
            
            if period == 'today':
                start_date = today
                end_date = today
            elif period == 'week':
                start_date = today - timedelta(days=7)
                end_date = today
            elif period == 'month':
                start_date = today - timedelta(days=30)
                end_date = today
            else:
                start_date = today
                end_date = today
            
            # Get margin data from SQL view (use sudo() for read-only models)
            margins = request.env['margin.kpi'].sudo().search([
                ('date', '>=', start_date),
                ('date', '<=', end_date)
            ])
            
            _logger.info("Margin KPIs: Found %d margin records for period %s to %s", len(margins), start_date, end_date)
            
            # Always use fallback to include POS orders (SQL view only has sale.order)
            # This ensures we get margins for both backend and POS sales
            _logger.info("Calculating margins from sale.order.line and pos.order.line (includes POS orders)")
            return self._calculate_margins_fallback(start_date, end_date)
        except Exception as e:
            _logger.error("Error getting margin KPIs: %s", str(e))
            # Try fallback on error
            try:
                return self._calculate_margins_fallback(start_date, end_date)
            except:
                return {'error': str(e)}
    
    def _calculate_margins_fallback(self, start_date, end_date):
        """Optimized margin calculation using read_group - handles large datasets efficiently"""
        try:
            from datetime import datetime
            start_dt = datetime.combine(start_date, datetime.min.time())
            end_dt = datetime.combine(end_date, datetime.max.time())
            
            # Use read_group for efficient aggregation by product
            domain = [
                ('order_id.state', 'in', ['sale', 'done']),
                ('order_id.date_order', '>=', start_dt),
                ('order_id.date_order', '<=', end_dt),
            ]
            
            # Aggregate by product in database (FAST - only processes aggregated data)
            product_groups = request.env['sale.order.line'].sudo().read_group(
                domain=domain,
                fields=['product_id', 'price_subtotal:sum', 'product_uom_qty:sum'],
                groupby=['product_id'],
                limit=500  # Limit to top 500 products for performance
            )
            
            # Get product costs in batch (single query)
            product_ids = [g['product_id'][0] for g in product_groups if g.get('product_id')]
            products = request.env['product.product'].sudo().browse(product_ids)
            product_data = {
                p.id: {
                    'name': p.name,
                    'cost': p.standard_price or 0,
                    'categ_id': p.categ_id.id if p.categ_id else None,
                    'categ_name': p.categ_id.name if p.categ_id else 'Uncategorized',
                }
                for p in products
            }
            
            # Calculate margins (only processing ~500 records instead of millions)
            product_margins = {}
            category_margins = {}
            total_sales = 0
            total_cost = 0
            
            for group in product_groups:
                if not group.get('product_id'):
                    continue
                    
                product_id = group['product_id'][0]
                product_info = product_data.get(product_id, {})
                if not product_info:
                    continue
                
                sales = group.get('price_subtotal', 0)
                qty = group.get('product_uom_qty', 0)
                cost_per_unit = product_info.get('cost', 0)
                cost = qty * cost_per_unit
                margin = sales - cost
                
                total_sales += sales
                total_cost += cost
                
                # Product margins
                product_margins[product_id] = {
                    'product_id': product_id,
                    'product_name': product_info.get('name', 'Unknown'),
                    'sales_amount': sales,
                    'margin_amount': margin,
                }
                
                # Category margins
                categ_id = product_info.get('categ_id')
                if categ_id:
                    if categ_id not in category_margins:
                        category_margins[categ_id] = {
                            'category_id': categ_id,
                            'category_name': product_info.get('categ_name', 'Uncategorized'),
                            'sales_amount': 0,
                            'cost_amount': 0,
                            'margin_amount': 0,
                        }
                    category_margins[categ_id]['sales_amount'] += sales
                    category_margins[categ_id]['cost_amount'] += cost
                    category_margins[categ_id]['margin_amount'] += margin
            
            # Get POS order lines (if POS module available) - also using read_group
            try:
                if 'pos.order.line' in request.env:
                    pos_domain = [
                        ('order_id.date_order', '>=', start_dt),
                        ('order_id.date_order', '<=', end_dt),
                        ('order_id.state', 'in', ['paid', 'done', 'invoiced']),
                    ]
                    pos_groups = request.env['pos.order.line'].sudo().read_group(
                        domain=pos_domain,
                        fields=['product_id', 'price_subtotal:sum', 'qty:sum'],
                        groupby=['product_id'],
                        limit=500
                    )
                    
                    # Get POS product costs
                    pos_product_ids = [g['product_id'][0] for g in pos_groups if g.get('product_id')]
                    pos_products = request.env['product.product'].sudo().browse(pos_product_ids)
                    pos_product_data = {
                        p.id: {
                            'name': p.name,
                            'cost': p.standard_price or 0,
                            'categ_id': p.categ_id.id if p.categ_id else None,
                            'categ_name': p.categ_id.name if p.categ_id else 'Uncategorized',
                        }
                        for p in pos_products
                    }
                    
                    for group in pos_groups:
                        if not group.get('product_id'):
                            continue
                            
                        product_id = group['product_id'][0]
                        product_info = pos_product_data.get(product_id, {})
                        if not product_info:
                            continue
                        
                        sales = group.get('price_subtotal', 0)
                        qty = group.get('qty', 0)
                        cost_per_unit = product_info.get('cost', 0)
                        cost = qty * cost_per_unit
                        margin = sales - cost
                        
                        total_sales += sales
                        total_cost += cost
                        
                        # Merge with existing product margins
                        if product_id in product_margins:
                            product_margins[product_id]['sales_amount'] += sales
                            product_margins[product_id]['margin_amount'] += margin
                        else:
                            product_margins[product_id] = {
                                'product_id': product_id,
                                'product_name': product_info.get('name', 'Unknown'),
                                'sales_amount': sales,
                                'margin_amount': margin,
                            }
                        
                        # Category margins
                        categ_id = product_info.get('categ_id')
                        if categ_id:
                            if categ_id not in category_margins:
                                category_margins[categ_id] = {
                                    'category_id': categ_id,
                                    'category_name': product_info.get('categ_name', 'Uncategorized'),
                                    'sales_amount': 0,
                                    'cost_amount': 0,
                                    'margin_amount': 0,
                                }
                            category_margins[categ_id]['sales_amount'] += sales
                            category_margins[categ_id]['cost_amount'] += cost
                            category_margins[categ_id]['margin_amount'] += margin
            except Exception as e:
                _logger.warning("Could not get POS order lines: %s", str(e))
            
            total_margin = total_sales - total_cost
            margin_percent = (total_margin / total_sales * 100) if total_sales > 0 else 0
            
            # Calculate margin percent for categories
            for cat in category_margins.values():
                if cat['sales_amount'] > 0:
                    cat['margin_percent'] = (cat['margin_amount'] / cat['sales_amount']) * 100
                else:
                    cat['margin_percent'] = 0
            
            # Sort and limit (already limited by read_group, but ensure top 10)
            top_profitable = sorted(
                product_margins.values(),
                key=lambda x: x['margin_amount'],
                reverse=True
            )[:10]
            
            loss_making = sorted(
                [p for p in product_margins.values() if p['margin_amount'] < 0],
                key=lambda x: x['margin_amount']
            )[:10]
            
            category_list = sorted(
                category_margins.values(),
                key=lambda x: x['margin_amount'],
                reverse=True
            )[:20]
            
            return {
                'success': True,
                'data': {
                    'total_sales': total_sales,
                    'total_cost': total_cost,
                    'total_margin': total_margin,
                    'margin_percent': margin_percent,
                    'top_profitable': top_profitable,
                    'loss_making': loss_making,
                    'category_margins': category_list,
                }
            }
        except Exception as e:
            _logger.error("Error in optimized margin calculation: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/get_top_products', type='json', auth='user', methods=['POST'])
    def get_top_products(self, limit=10, days=30, **kwargs):
        """Get top products by revenue using read_group - OPTIMIZED for large datasets"""
        try:
            from datetime import date, timedelta
            date_from = (date.today() - timedelta(days=days)).strftime('%Y-%m-%d')
            
            # Use read_group for efficient aggregation in database
            groups = request.env['sale.order.line'].sudo().read_group(
                domain=[
                    ('order_id.state', 'in', ['sale', 'done']),
                    ('order_id.date_order', '>=', date_from)
                ],
                fields=['product_id', 'price_subtotal:sum', 'product_uom_qty:sum'],
                groupby=['product_id'],
                orderby='price_subtotal desc',
                limit=int(limit)
            )
            
            return {
                'success': True,
                'data': groups
            }
        except Exception as e:
            _logger.error("Error getting top products: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/get_orders_analytics', type='json', auth='user', methods=['POST'])
    def get_orders_analytics(self, **kwargs):
        """Get all order statistics in ONE optimized query using read_group"""
        try:
            # Single read_group query instead of 5 separate searchCount queries
            groups = request.env['sale.order'].sudo().read_group(
                domain=[],
                fields=['state', 'amount_total:sum'],
                groupby=['state']
            )
            
            # Convert to dict for easy access
            stats = {}
            total_amount = 0
            for g in groups:
                state = g.get('state', 'draft')
                count = g.get('state_count', 0)
                amount = g.get('amount_total', 0)
                stats[state] = {
                    'count': count,
                    'amount': amount
                }
                if state in ['sale', 'done']:
                    total_amount += amount
            
            # Calculate average
            confirmed_count = stats.get('sale', {}).get('count', 0) + stats.get('done', {}).get('count', 0)
            avg_amount = total_amount / confirmed_count if confirmed_count > 0 else 0
            
            return {
                'success': True,
                'data': {
                    'total_orders': sum(s.get('count', 0) for s in stats.values()),
                    'quotations': stats.get('draft', {}).get('count', 0) + stats.get('sent', {}).get('count', 0),
                    'confirmed_orders': stats.get('sale', {}).get('count', 0),
                    'done_orders': stats.get('done', {}).get('count', 0),
                    'cancelled_orders': stats.get('cancel', {}).get('count', 0),
                    'total_amount': total_amount,
                    'avg_amount': avg_amount,
                }
            }
        except Exception as e:
            _logger.error("Error getting orders analytics: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/get_top_customers', type='json', auth='user', methods=['POST'])
    def get_top_customers(self, limit=10, days=90, by_revenue=True, **kwargs):
        """Get top customers by revenue or order count - OPTIMIZED"""
        try:
            from datetime import date, timedelta
            date_from = (date.today() - timedelta(days=days)).strftime('%Y-%m-%d')
            
            if by_revenue:
                # Group by customer and sum revenue
                groups = request.env['sale.order'].sudo().read_group(
                    domain=[
                        ('state', 'in', ['sale', 'done']),
                        ('date_order', '>=', date_from)
                    ],
                    fields=['partner_id', 'amount_total:sum'],
                    groupby=['partner_id'],
                    orderby='amount_total desc',
                    limit=int(limit)
                )
            else:
                # Group by customer and count orders
                groups = request.env['sale.order'].sudo().read_group(
                    domain=[
                        ('date_order', '>=', date_from)
                    ],
                    fields=['partner_id'],
                    groupby=['partner_id'],
                    orderby='partner_id_count desc',
                    limit=int(limit)
                )
            
            return {
                'success': True,
                'data': groups
            }
        except Exception as e:
            _logger.error("Error getting top customers: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/get_monthly_revenue', type='json', auth='user', methods=['POST'])
    def get_monthly_revenue(self, months=12, **kwargs):
        """Get monthly revenue using read_group - OPTIMIZED"""
        try:
            from datetime import date, timedelta
            date_from = (date.today() - timedelta(days=months * 30)).strftime('%Y-%m-%d')
            
            # Group by month using date_trunc (PostgreSQL) or similar
            # For Odoo, we'll group by date_order and aggregate
            groups = request.env['sale.order'].sudo().read_group(
                domain=[
                    ('state', 'in', ['sale', 'done']),
                    ('date_order', '>=', date_from)
                ],
                fields=['date_order', 'amount_total:sum'],
                groupby=['date_order:month'],
                orderby='date_order:month asc',
                limit=months
            )
            
            return {
                'success': True,
                'data': groups
            }
        except Exception as e:
            _logger.error("Error getting monthly revenue: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/get_chart_data_optimized', type='json', auth='user', methods=['POST'])
    def get_chart_data_optimized(self, chart_type='orders_over_time', days=30, **kwargs):
        """Get optimized chart data using read_group"""
        try:
            from datetime import date, timedelta
            date_from = (date.today() - timedelta(days=days)).strftime('%Y-%m-%d')
            
            if chart_type == 'orders_over_time':
                # Orders by date
                groups = request.env['sale.order'].sudo().read_group(
                    domain=[('date_order', '>=', date_from)],
                    fields=['date_order'],
                    groupby=['date_order:day'],
                    orderby='date_order:day asc'
                )
                return {
                    'success': True,
                    'data': {
                        'labels': [g.get('date_order:day', '') for g in groups],
                        'data': [g.get('date_order_count', 0) for g in groups]
                    }
                }
            elif chart_type == 'orders_by_status':
                # Orders by status
                groups = request.env['sale.order'].sudo().read_group(
                    domain=[],
                    fields=['state'],
                    groupby=['state']
                )
                return {
                    'success': True,
                    'data': {
                        'labels': [g.get('state', '') for g in groups],
                        'data': [g.get('state_count', 0) for g in groups]
                    }
                }
            elif chart_type == 'revenue_trend':
                # Revenue by date
                groups = request.env['sale.order'].sudo().read_group(
                    domain=[
                        ('state', 'in', ['sale', 'done']),
                        ('date_order', '>=', date_from)
                    ],
                    fields=['date_order', 'amount_total:sum'],
                    groupby=['date_order:day'],
                    orderby='date_order:day asc'
                )
                return {
                    'success': True,
                    'data': {
                        'labels': [g.get('date_order:day', '') for g in groups],
                        'data': [g.get('amount_total', 0) for g in groups]
                    }
                }
            elif chart_type == 'top_products_by_sales':
                # Top products by revenue
                groups = request.env['sale.order.line'].sudo().read_group(
                    domain=[
                        ('order_id.state', 'in', ['sale', 'done']),
                        ('order_id.date_order', '>=', date_from)
                    ],
                    fields=['product_id', 'price_subtotal:sum'],
                    groupby=['product_id'],
                    orderby='price_subtotal desc',
                    limit=10
                )
                return {
                    'success': True,
                    'data': {
                        'labels': [g.get('product_id', [False, ''])[1] if g.get('product_id') else '' for g in groups],
                        'data': [g.get('price_subtotal', 0) for g in groups]
                    }
                }
            elif chart_type == 'top_customers_by_orders':
                # Top customers by order count
                groups = request.env['sale.order'].sudo().read_group(
                    domain=[('date_order', '>=', date_from)],
                    fields=['partner_id'],
                    groupby=['partner_id'],
                    orderby='partner_id_count desc',
                    limit=10
                )
                return {
                    'success': True,
                    'data': {
                        'labels': [g.get('partner_id', [False, ''])[1] if g.get('partner_id') else '' for g in groups],
                        'data': [g.get('partner_id_count', 0) for g in groups]
                    }
                }
            else:
                return {'error': 'Invalid chart type'}
        except Exception as e:
            _logger.error("Error getting optimized chart data: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/pos_action', type='json', auth='user', methods=['POST'])
    def pos_action(self, action_type, session_id=None, **kwargs):
        """Execute POS actions"""
        try:
            if action_type == 'open_session':
                # Return action to open POS session in a dialog to avoid leaving the dashboard
                return {
                    'success': True,
                    'action': {
                        'type': 'ir.actions.act_window',
                        'name': 'POS Session',
                        'res_model': 'pos.session',
                        'views': [[False, 'form']],
                        'res_id': session_id,
                        'target': 'new',  # open in dialog, keep dashboard in background
                    }
                }
            elif action_type == 'force_close':
                if session_id:
                    session = request.env['pos.session'].browse(session_id)
                    if session.exists():
                        if session.state == 'opened':
                            session.action_pos_session_closing_control()
                            return {'success': True, 'message': 'Session closed successfully'}
                        else:
                            # Session already closed - not an error, just inform
                            return {'success': True, 'message': 'Session already closed'}
                    else:
                        return {'error': 'Session not found'}
                return {'error': 'No session ID provided'}
            elif action_type == 'drill_down_orders':
                # Return action to view orders in a dialog (no full redirect)
                # Only returned when explicitly requested (button click)
                domain = []
                if session_id:
                    domain = [('session_id', '=', session_id)]
                else:
                    # For today's orders, use date filter
                    from datetime import date
                    today = date.today()
                    domain = [
                        ('date_order', '>=', today.strftime('%Y-%m-%d 00:00:00')),
                        ('date_order', '<', (today + timedelta(days=1)).strftime('%Y-%m-%d 00:00:00')),
                        ('state', 'in', ['sale', 'done'])
                    ]
                return {
                    'success': True,
                    'action': {
                        'type': 'ir.actions.act_window',
                        'name': 'Orders',
                        'res_model': 'sale.order',
                        'views': [[False, 'tree'], [False, 'form']],
                        'domain': domain,
                        'target': 'new',  # open in dialog, keep dashboard
                    }
                }
            else:
                return {'error': 'Invalid action type'}
        except Exception as e:
            _logger.error("Error executing POS action: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/update_user_access', type='json', auth='user', methods=['POST'])
    def update_user_access(self, user_id, group_type, enabled, **kwargs):
        """Update user access groups (admin / portal / internal).

        This endpoint is used by the Users Dashboard to manage access rights.
        Security:
            - Only system administrators (base.group_system) are allowed to modify access.
        """
        try:
            # Ensure only administrators can change access rights
            if not request.env.user.has_group('base.group_system'):
                return {'error': 'Only administrators can manage access rights.'}

            user = request.env['res.users'].browse(int(user_id))
            if not user.exists():
                return {'error': 'User not found'}

            group_xml_map = {
                'admin': 'base.group_system',
                'portal': 'base.group_portal',
                'internal': 'base.group_user',
            }

            if group_type not in group_xml_map:
                return {'error': 'Invalid group type'}

            group = request.env.ref(group_xml_map[group_type], raise_if_not_found=False)
            if not group:
                return {'error': 'Group not found'}

            commands = []
            if enabled:
                # Add group
                commands.append((4, group.id))
            else:
                # Remove group
                commands.append((3, group.id))

            user.write({'groups_id': commands})

            return {'success': True}
        except Exception as e:
            _logger.error("Error updating user access: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/get_pricelist_data', type='json', auth='user', methods=['POST'])
    def get_pricelist_data(self, **kwargs):
        """Get pricelist data including active pricelists, promotions, and conflicts"""
        try:
            from datetime import date, timedelta
            today = date.today()
            
            # Get active pricelists
            pricelists = request.env['product.pricelist'].search([
                ('active', '=', True)
            ], limit=50)
            
            pricelist_data = []
            promotions = []
            ending_soon = []
            
            for pricelist in pricelists:
                item_count = len(pricelist.item_ids)
                pricelist_data.append({
                    'id': pricelist.id,
                    'name': pricelist.name,
                    'type': 'Public',  # In Odoo 16, all pricelists are accessible
                    'item_count': item_count,
                    'active': pricelist.active,
                })
                
                # Check for promotions (items with date ranges)
                for item in pricelist.item_ids:
                    if item.date_start or item.date_end:
                        promo_data = {
                            'id': item.id,
                            'name': f"{pricelist.name} - {item.name or 'Promotion'}",
                            'pricelist_id': pricelist.id,
                            'pricelist_name': pricelist.name,
                            'discount': item.price_discount or 0,
                            'start_date': item.date_start.strftime('%Y-%m-%d') if item.date_start else None,
                            'end_date': item.date_end.strftime('%Y-%m-%d') if item.date_end else None,
                        }
                        
                        if item.date_start and item.date_start <= today and (not item.date_end or item.date_end >= today):
                            promotions.append(promo_data)
                        
                        # Check if ending soon (within 7 days)
                        if item.date_end:
                            days_left = (item.date_end - today).days
                            if 0 <= days_left <= 7:
                                promo_data['days_left'] = days_left
                                ending_soon.append(promo_data)
            
            # Detect conflicts (same product in multiple active pricelists with overlapping dates)
            conflicts = []
            all_items = request.env['product.pricelist.item'].search([
                ('pricelist_id.active', '=', True),
                '|', ('date_start', '!=', False), ('date_end', '!=', False)
            ])
            
            # Simple conflict detection: same product in multiple pricelists
            product_pricelists = {}
            for item in all_items:
                product_id = item.product_id.id if item.product_id else None
                if product_id:
                    if product_id not in product_pricelists:
                        product_pricelists[product_id] = []
                    product_pricelists[product_id].append({
                        'item_id': item.id,
                        'pricelist_id': item.pricelist_id.id,
                        'pricelist_name': item.pricelist_id.name,
                    })
            
            # Find conflicts
            for product_id, pricelist_list in product_pricelists.items():
                if len(pricelist_list) > 1:
                    product = request.env['product.product'].browse(product_id)
                    for i, p1 in enumerate(pricelist_list):
                        for p2 in pricelist_list[i+1:]:
                            conflicts.append({
                                'id': f"{product_id}_{p1['pricelist_id']}_{p2['pricelist_id']}",
                                'product_id': product_id,
                                'product_name': product.name,
                                'pricelist1_id': p1['pricelist_id'],
                                'pricelist1_name': p1['pricelist_name'],
                                'pricelist2_id': p2['pricelist_id'],
                                'pricelist2_name': p2['pricelist_name'],
                                'conflict_type': 'Overlap',
                            })
            
            return {
                'success': True,
                'data': {
                    'pricelists': pricelist_data,
                    'promotions': promotions,
                    'ending_soon': ending_soon,
                    'conflicts': conflicts[:50],  # Limit conflicts
                }
            }
        except Exception as e:
            _logger.error("Error getting pricelist data: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/pricelist_action', type='json', auth='user', methods=['POST'])
    def pricelist_action(self, action_type, promotion_id=None, **kwargs):
        """Execute pricelist actions"""
        try:
            if action_type == 'disable_promotion':
                if promotion_id:
                    item = request.env['product.pricelist.item'].browse(promotion_id)
                    if item.exists():
                        item.write({'active': False})
                        return {'success': True, 'message': 'Promotion disabled successfully'}
                return {'error': 'Promotion not found'}
            return {'error': 'Invalid action type'}
        except Exception as e:
            _logger.error("Error executing pricelist action: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/get_cash_payments_data', type='json', auth='user', methods=['POST'])
    def get_cash_payments_data(self, **kwargs):
        """Get cash & payments data including POS cash, differences, payment methods, and pending invoices"""
        try:
            from datetime import date, timedelta
            today = date.today()
            
            cash_data = {
                'total_cash': 0,
                'active_sessions': 0,
                'cash_difference': 0,
                'sessions_with_diff': 0,
                'pending_amount': 0,
            }
            payment_methods = []
            pending_invoices = []
            alerts = []
            
            # Get POS cash data (if POS module is installed)
            try:
                if 'pos.session' in request.env:
                    active_sessions = request.env['pos.session'].sudo().search([
                        ('state', '=', 'opened')
                    ])
                    
                    cash_data['active_sessions'] = len(active_sessions)
                    
                    for session in active_sessions:
                        # Calculate cash in register
                        if hasattr(session, 'cash_register_balance_end') and session.cash_register_balance_end:
                            cash_data['total_cash'] += session.cash_register_balance_end
                        
                        # Check for cash differences
                        if hasattr(session, 'cash_register_balance_start') and hasattr(session, 'cash_register_balance_end'):
                            start = session.cash_register_balance_start or 0
                            end = session.cash_register_balance_end or 0
                            difference = abs(end - start)
                            
                            if difference > 0:
                                cash_data['cash_difference'] += difference
                                cash_data['sessions_with_diff'] += 1
                                
                                # Create alert for significant differences
                                if difference > 100:
                                    alerts.append({
                                        'id': f"cash_diff_{session.id}",
                                        'alert_type': 'cash_difference',
                                        'severity': 'critical' if difference > 500 else 'warning',
                                        'session_id': session.id,
                                        'session_name': session.name,
                                        'message': f'Cash difference of {difference:.2f} in session {session.name}',
                                        'amount': difference,
                                    })
            except Exception as e:
                _logger.warning("Could not get POS cash data: %s", str(e))
            
            # Get payment methods distribution (from account.payment)
            try:
                # Get payments from today
                payments = request.env['account.payment'].sudo().search([
                    ('date', '=', today),
                    ('state', 'in', ['posted', 'reconciled']),
                ])
                
                method_totals = {}
                total_payment_amount = 0
                
                for payment in payments:
                    method_name = payment.journal_id.name if payment.journal_id else 'Unknown'
                    amount = payment.amount
                    total_payment_amount += amount
                    
                    if method_name not in method_totals:
                        method_totals[method_name] = {
                            'id': payment.journal_id.id if payment.journal_id else 0,
                            'name': method_name,
                            'amount': 0,
                            'count': 0,
                        }
                    method_totals[method_name]['amount'] += amount
                    method_totals[method_name]['count'] += 1
                
                # Calculate percentages
                for method in method_totals.values():
                    method['percentage'] = (method['amount'] / total_payment_amount * 100) if total_payment_amount > 0 else 0
                
                payment_methods = sorted(
                    method_totals.values(),
                    key=lambda x: x['amount'],
                    reverse=True
                )
            except Exception as e:
                _logger.warning("Could not get payment methods data: %s", str(e))
            
            # Get pending invoices (draft invoices)
            try:
                pending = request.env['account.move'].sudo().search([
                    ('move_type', '=', 'out_invoice'),
                    ('state', '=', 'draft'),
                    ('invoice_date_due', '<=', today + timedelta(days=30)),  # Due within 30 days
                ], limit=50, order='invoice_date_due asc')
                
                for invoice in pending:
                    pending_invoices.append({
                        'id': invoice.id,
                        'name': invoice.name,
                        'partner_name': invoice.partner_id.name if invoice.partner_id else 'N/A',
                        'date': invoice.invoice_date.strftime('%Y-%m-%d') if invoice.invoice_date else 'N/A',
                        'amount': invoice.amount_total,
                    })
                    cash_data['pending_amount'] += invoice.amount_total
            except Exception as e:
                _logger.warning("Could not get pending invoices: %s", str(e))
            
            return {
                'success': True,
                'data': {
                    'cash_data': cash_data,
                    'payment_methods': payment_methods,
                    'pending_invoices': pending_invoices,
                    'alerts': alerts,
                }
            }
        except Exception as e:
            _logger.error("Error getting cash & payments data: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/cash_action', type='json', auth='user', methods=['POST'])
    def cash_action(self, action_type, session_id=None, invoice_id=None, **kwargs):
        """Execute cash & payments actions"""
        try:
            if action_type == 'validate_invoice':
                if invoice_id:
                    invoice = request.env['account.move'].browse(invoice_id)
                    if invoice.exists() and invoice.state == 'draft':
                        invoice.action_post()
                        return {'success': True, 'message': 'Invoice validated successfully'}
                return {'error': 'Invoice not found or already validated'}
            elif action_type == 'lock_pos':
                if session_id:
                    session = request.env['pos.session'].browse(session_id)
                    if session.exists() and session.state == 'opened':
                        # Lock POS session (if method exists)
                        if hasattr(session, 'action_pos_session_lock'):
                            session.action_pos_session_lock()
                        return {'success': True, 'message': 'POS session locked successfully'}
                return {'error': 'Session not found or already closed'}
            return {'error': 'Invalid action type'}
        except Exception as e:
            _logger.error("Error executing cash action: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/get_system_health', type='json', auth='user', methods=['POST'])
    def get_system_health(self, **kwargs):
        """Get system health data including slow queries, POS load times, cache, and failed crons"""
        try:
            from datetime import datetime, timedelta
            health_data = {
                'status': 'healthy',
                'message': 'All systems operational',
            }
            slow_queries = []
            pos_load_times = []
            cache_stats = {
                'hits': 0,
                'misses': 0,
                'hit_rate': 0,
            }
            failed_crons = []
            
            # Check for slow queries (simplified - in production, use pg_stat_statements)
            # For now, we'll check ir.logging for slow operations
            try:
                # Get recent slow operations from logs (if available)
                slow_ops = request.env['ir.logging'].sudo().search([
                    ('type', '=', 'server'),
                    ('create_date', '>=', datetime.now() - timedelta(hours=24)),
                    ('name', 'ilike', '%slow%'),
                ], limit=10, order='create_date desc')
                
                for log in slow_ops:
                    slow_queries.append({
                        'id': log.id,
                        'query': log.message[:100] if log.message else 'N/A',
                        'duration': 0,  # Would need actual query timing
                        'count': 1,
                    })
            except:
                pass
            
            # Get POS load times (if POS module is installed)
            try:
                if 'pos.session' in request.env:
                    recent_sessions = request.env['pos.session'].sudo().search([
                        ('start_at', '>=', datetime.now() - timedelta(days=1)),
                    ], limit=20, order='start_at desc')
                    
                    for session in recent_sessions:
                        if session.start_at and session.opening_balance:
                            # Estimate load time (simplified)
                            load_time = 0  # Would need actual timing data
                            pos_load_times.append({
                                'id': session.id,
                                'session_name': session.name,
                                'load_time': load_time,
                                'status': 'normal' if load_time < 5 else 'slow',
                            })
            except:
                pass
            
            # Get cache stats (simplified - Odoo doesn't expose cache stats directly)
            # In production, you'd need to implement cache monitoring
            try:
                # Placeholder - would need custom cache monitoring
                cache_stats = {
                    'hits': 0,
                    'misses': 0,
                    'hit_rate': 0,
                }
            except:
                pass
            
            # Get failed cron jobs
            try:
                crons = request.env['ir.cron'].sudo().search([
                    ('active', '=', True),
                ])
                
                for cron in crons:
                    # Check if cron has failed recently (simplified check)
                    # In production, you'd check cron execution logs
                    if cron.numbercall and cron.numbercall < 0:
                        failed_crons.append({
                            'id': cron.id,
                            'name': cron.name,
                            'last_run': cron.lastcall.strftime('%Y-%m-%d %H:%M:%S') if cron.lastcall else 'Never',
                            'error': 'Cron execution limit reached',
                        })
            except:
                pass
            
            # Determine overall health status
            if len(failed_crons) > 0 or len(slow_queries) > 5:
                health_data['status'] = 'warning'
                health_data['message'] = 'Some issues detected'
            if len(failed_crons) > 5 or len(slow_queries) > 10:
                health_data['status'] = 'critical'
                health_data['message'] = 'Multiple issues detected'
            
            return {
                'success': True,
                'data': {
                    'health': health_data,
                    'slow_queries': slow_queries[:20],
                    'pos_load_times': pos_load_times[:20],
                    'cache_stats': cache_stats,
                    'failed_crons': failed_crons[:20],
                }
            }
        except Exception as e:
            _logger.error("Error getting system health: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/check_alerts', type='json', auth='user', methods=['POST'])
    def check_alerts(self, **kwargs):
        """Check and create new alerts"""
        try:
            request.env['pos.session.alert'].sudo().check_alerts()
            alerts = request.env['pos.session.alert'].sudo().search([
                ('is_resolved', '=', False)
            ], order='severity desc, create_date desc', limit=20)
            
            return {
                'success': True,
                'alerts': [{
                    'id': a.id,
                    'name': a.name,
                    'alert_type': a.alert_type,
                    'severity': a.severity,
                    'message': a.message,
                    'session_id': a.session_id.id if a.session_id else None,
                    'session_name': a.session_id.name if a.session_id else None,
                } for a in alerts]
            }
        except Exception as e:
            _logger.error("Error checking alerts: %s", str(e))
            return {'error': str(e)}
