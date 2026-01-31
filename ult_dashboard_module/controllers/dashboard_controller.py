# -*- coding: utf-8 -*-

import json
import logging
from datetime import timedelta
from odoo import http, fields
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
    def get_sales_pos_kpis(self, start_date=None, end_date=None, **kwargs):
        """Get real-time Sales & POS KPIs with optional date range"""
        try:
            from datetime import date, datetime
            today = date.today()
            
            # Use provided date range or default to today
            if start_date:
                try:
                    start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
                except:
                    start_date = today
            else:
                start_date = today
                
            if end_date:
                try:
                    end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
                except:
                    end_date = today
            else:
                end_date = today
            
            # If date range is provided, calculate KPIs for that range
            # Otherwise, get today's KPI from SQL view
            if start_date != today or end_date != today:
                # Calculate KPIs for date range using fallback method
                return self._calculate_kpis_fallback_for_range(start_date, end_date)
            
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

    def _calculate_kpis_fallback_for_range(self, start_date, end_date):
        """Calculate KPIs for a date range"""
        try:
            from datetime import datetime, timedelta
            
            # Calculate sales for date range
            sale_orders = request.env['sale.order'].search([
                ('date_order', '>=', datetime.combine(start_date, datetime.min.time())),
                ('date_order', '<=', datetime.combine(end_date, datetime.max.time())),
                ('state', 'in', ['sale', 'done'])
            ])
            
            today_sales_amount = sum(sale_orders.mapped('amount_total'))
            today_sales_orders = len(sale_orders)
            
            # Calculate POS orders for date range
            pos_sales_amount = 0
            pos_sales_orders = 0
            try:
                if 'pos.order' in request.env:
                    pos_orders = request.env['pos.order'].search([
                        ('date_order', '>=', datetime.combine(start_date, datetime.min.time())),
                        ('date_order', '<=', datetime.combine(end_date, datetime.max.time())),
                    ])
                    pos_sales_amount = sum(pos_orders.mapped('amount_total'))
                    pos_sales_orders = len(pos_orders)
            except:
                pass
            
            total_sales = today_sales_amount + pos_sales_amount
            total_orders = today_sales_orders + pos_sales_orders
            average_basket = total_sales / total_orders if total_orders > 0 else 0
            
            return {
                'success': True,
                'data': {
                    'today_sales_amount': total_sales,
                    'today_sales_orders': total_orders,
                    'pos_sales_amount': pos_sales_amount,
                    'pos_sales_orders': pos_sales_orders,
                    'backend_sales_amount': today_sales_amount,
                    'backend_sales_orders': today_sales_orders,
                    'average_basket_value': average_basket,
                    'conversion_rate': 0.0,
                    'refunds_amount': 0.0,
                    'refunds_count': 0,
                    'active_pos_sessions': [],
                    'alerts': [],
                }
            }
        except Exception as e:
            _logger.error("Error calculating KPIs for range: %s", str(e))
            return {'error': str(e)}

    def _calculate_kpis_fallback(self, today):
        """Fallback KPI calculation if SQL view not available"""
        try:
            # Today sales
            today_orders = request.env['sale.order'].search([
                ('date_order', '>=', today.strftime('%Y-%m-%d 00:00:00')),
                ('date_order', '<', (today + timedelta(days=1)).strftime('%Y-%m-%d 00:00:00')),
                ('state', 'in', ['sale', 'done'])
            ])
            today_sales_amount = sum(today_orders.mapped('amount_total'))
            today_sales_orders = len(today_orders)
            
            # POS sales (if point_of_sale module available)
            pos_sales_amount = 0
            pos_sales_orders = 0
            try:
                pos_orders = request.env['pos.order'].search([
                    ('date_order', '>=', today.strftime('%Y-%m-%d 00:00:00')),
                    ('date_order', '<', (today + timedelta(days=1)).strftime('%Y-%m-%d 00:00:00')),
                ])
                pos_sales_amount = sum(pos_orders.mapped('amount_total'))
                pos_sales_orders = len(pos_orders)
            except:
                pass
            
            # Backend sales
            backend_sales_amount = today_sales_amount - pos_sales_amount
            backend_sales_orders = today_sales_orders - pos_sales_orders
            
            # Average basket
            avg_basket = today_sales_amount / today_sales_orders if today_sales_orders > 0 else 0
            
            # Refunds (Odoo 16 uses move_type instead of type)
            refunds = request.env['account.move'].search([
                ('move_type', '=', 'out_refund'),
                ('date', '=', today),
                ('state', '!=', 'cancel')
            ])
            refunds_amount = sum(refunds.mapped('amount_total'))
            refunds_count = len(refunds)
            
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
            _logger.error("Error in fallback KPI calculation: %s", str(e))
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
        """Fallback margin calculation from sale.order.line and pos.order.line (includes POS orders)"""
        try:
            from datetime import datetime
            total_sales = 0
            total_cost = 0
            product_margins = {}
            category_margins = {}
            
            # Get sale order lines (backend sales)
            domain = [
                ('order_id.state', 'in', ['sale', 'done']),
                ('order_id.date_order', '>=', datetime.combine(start_date, datetime.min.time())),
                ('order_id.date_order', '<=', datetime.combine(end_date, datetime.max.time())),
            ]
            order_lines = request.env['sale.order.line'].sudo().search(domain)
            
            for line in order_lines:
                product = line.product_id
                if not product:
                    continue
                
                cost_per_unit = product.standard_price or 0
                line_cost = line.product_uom_qty * cost_per_unit
                line_sales = line.price_subtotal
                line_margin = line_sales - line_cost
                
                total_sales += line_sales
                total_cost += line_cost
                
                # Product margins
                if product.id not in product_margins:
                    product_margins[product.id] = {
                        'product_id': product.id,
                        'product_name': product.name,
                        'sales_amount': 0,
                        'margin_amount': 0,
                    }
                product_margins[product.id]['sales_amount'] += line_sales
                product_margins[product.id]['margin_amount'] += line_margin
                
                # Category margins
                if product.categ_id:
                    cat_id = product.categ_id.id
                    if cat_id not in category_margins:
                        category_margins[cat_id] = {
                            'category_id': cat_id,
                            'category_name': product.categ_id.name,
                            'sales_amount': 0,
                            'cost_amount': 0,
                            'margin_amount': 0,
                        }
                    category_margins[cat_id]['sales_amount'] += line_sales
                    category_margins[cat_id]['cost_amount'] += line_cost
                    category_margins[cat_id]['margin_amount'] += line_margin
            
            # Get POS order lines (POS sales)
            try:
                if 'pos.order.line' in request.env:
                    pos_domain = [
                        ('order_id.date_order', '>=', datetime.combine(start_date, datetime.min.time())),
                        ('order_id.date_order', '<=', datetime.combine(end_date, datetime.max.time())),
                        ('order_id.state', 'in', ['paid', 'done', 'invoiced']),
                    ]
                    pos_lines = request.env['pos.order.line'].sudo().search(pos_domain)
                    
                    for line in pos_lines:
                        product = line.product_id
                        if not product:
                            continue
                        
                        cost_per_unit = product.standard_price or 0
                        line_cost = line.qty * cost_per_unit
                        line_sales = line.price_subtotal
                        line_margin = line_sales - line_cost
                        
                        total_sales += line_sales
                        total_cost += line_cost
                        
                        # Product margins
                        if product.id not in product_margins:
                            product_margins[product.id] = {
                                'product_id': product.id,
                                'product_name': product.name,
                                'sales_amount': 0,
                                'margin_amount': 0,
                            }
                        product_margins[product.id]['sales_amount'] += line_sales
                        product_margins[product.id]['margin_amount'] += line_margin
                        
                        # Category margins
                        if product.categ_id:
                            cat_id = product.categ_id.id
                            if cat_id not in category_margins:
                                category_margins[cat_id] = {
                                    'category_id': cat_id,
                                    'category_name': product.categ_id.name,
                                    'sales_amount': 0,
                                    'cost_amount': 0,
                                    'margin_amount': 0,
                                }
                            category_margins[cat_id]['sales_amount'] += line_sales
                            category_margins[cat_id]['cost_amount'] += line_cost
                            category_margins[cat_id]['margin_amount'] += line_margin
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
            
            top_profitable = sorted(
                product_margins.values(),
                key=lambda x: x['margin_amount'],
                reverse=True
            )[:10]
            
            loss_making = [
                p for p in product_margins.values()
                if p['margin_amount'] < 0
            ]
            loss_making = sorted(loss_making, key=lambda x: x['margin_amount'])[:10]
            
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
            _logger.error("Error in fallback margin calculation: %s", str(e))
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

    @http.route('/dashboard/get_user_access_rights', type='json', auth='user', methods=['POST'])
    def get_user_access_rights(self, user_id=None, search=None, offset=0, limit=80, **kwargs):
        """Return real access rights (ir.model.access) for the given user.

        This returns the *effective* access lines coming from the user's groups:
        - direct groups + implied groups (recursive)
        - plus public access lines (group_id IS NULL)

        Security:
            - Only system administrators (base.group_system) are allowed to read this dataset,
              because it exposes security configuration across the database.
        Performance:
            - Uses SQL with pagination (offset/limit) and optional ILIKE filtering.
        """
        try:
            if not request.env.user.has_group('base.group_system'):
                return {'success': False, 'error': 'Only administrators can view access rights.'}

            if not user_id:
                return {'success': False, 'error': 'Missing user_id'}

            user = request.env['res.users'].sudo().browse(int(user_id))
            if not user.exists():
                return {'success': False, 'error': 'User not found'}

            # Resolve all groups including implied groups (recursive)
            groups = user.groups_id.sudo()
            all_group_ids = set(groups.ids)
            # BFS over implied groups to avoid recursion depth and duplicates
            queue = list(groups)
            while queue:
                grp = queue.pop()
                implied = grp.implied_ids.sudo()
                for ig in implied:
                    if ig.id not in all_group_ids:
                        all_group_ids.add(ig.id)
                        queue.append(ig)

            # Sanitize pagination
            try:
                offset = max(0, int(offset))
            except Exception:
                offset = 0
            try:
                limit = int(limit)
            except Exception:
                limit = 80
            limit = min(max(1, limit), 500)

            term = (search or '').strip()
            lang = request.env.context.get('lang') or request.env.lang or 'en_US'
            params = {
                # psycopg2 expands tuples safely for "IN %(group_ids)s"
                'group_ids': tuple(all_group_ids) if all_group_ids else (-1,),
                'offset': offset,
                'limit': limit,
                'lang': lang,
            }

            where = [
                "(ama.group_id IS NULL OR ama.group_id IN %(group_ids)s)",
            ]

            if term:
                params['term'] = f"%{term}%"
                where.append("("
                             "ama.name ILIKE %(term)s OR "
                             "im.model ILIKE %(term)s OR "
                             "COALESCE(im.name->>%(lang)s, '') ILIKE %(term)s OR "
                             "COALESCE(rg.name->>%(lang)s, '') ILIKE %(term)s"
                             ")")

            where_sql = " AND ".join(where)

            # Total count (for pagination UI)
            request.env.cr.execute(f"""
                SELECT COUNT(1)
                FROM ir_model_access ama
                JOIN ir_model im ON im.id = ama.model_id
                LEFT JOIN res_groups rg ON rg.id = ama.group_id
                WHERE {where_sql}
            """, params)
            total = request.env.cr.fetchone()[0] or 0

            # Paged rows
            request.env.cr.execute(f"""
                SELECT
                    ama.id,
                    ama.name,
                    im.model AS model,
                    COALESCE(im.name->>%(lang)s, '') AS model_name,
                    ama.group_id,
                    COALESCE(rg.name->>%(lang)s, '') AS group_name,
                    ama.perm_read,
                    ama.perm_write,
                    ama.perm_create,
                    ama.perm_unlink
                FROM ir_model_access ama
                JOIN ir_model im ON im.id = ama.model_id
                LEFT JOIN res_groups rg ON rg.id = ama.group_id
                WHERE {where_sql}
                ORDER BY im.model, COALESCE(rg.name->>%(lang)s, ''), ama.name
                OFFSET %(offset)s
                LIMIT %(limit)s
            """, params)

            rows = []
            for r in request.env.cr.dictfetchall():
                rows.append({
                    'id': r['id'],
                    'access_name': r['name'],
                    'model': r['model'],
                    'model_name': r['model_name'],
                    'group_id': r['group_id'],
                    'group_name': r['group_name'] or 'Public',
                    'perm_read': bool(r['perm_read']),
                    'perm_write': bool(r['perm_write']),
                    'perm_create': bool(r['perm_create']),
                    'perm_unlink': bool(r['perm_unlink']),
                })

            return {
                'success': True,
                'total': total,
                'offset': offset,
                'limit': limit,
                'rows': rows,
            }
        except Exception as e:
            _logger.error("Error getting user access rights: %s", str(e))
            return {'success': False, 'error': str(e)}

    @http.route('/dashboard/get_user_access_rights_summary', type='json', auth='user', methods=['POST'])
    def get_user_access_rights_summary(self, user_id=None, **kwargs):
        """Return simplified access rights aggregated by "app" (based on model prefix).

        Example apps: Achats, Vente, Inventaire, Comptabilité, Employés, POS, etc.

        Security:
            - Only system administrators (base.group_system).
        """
        try:
            if not request.env.user.has_group('base.group_system'):
                return {'success': False, 'error': 'Only administrators can view access rights.'}
            if not user_id:
                return {'success': False, 'error': 'Missing user_id'}

            user = request.env['res.users'].sudo().browse(int(user_id))
            if not user.exists():
                return {'success': False, 'error': 'User not found'}

            # Resolve groups + implied groups
            groups = user.groups_id.sudo()
            all_group_ids = set(groups.ids)
            queue = list(groups)
            while queue:
                grp = queue.pop()
                for ig in grp.implied_ids.sudo():
                    if ig.id not in all_group_ids:
                        all_group_ids.add(ig.id)
                        queue.append(ig)

            params = {
                'group_ids': tuple(all_group_ids) if all_group_ids else (-1,),
            }

            # Aggregate per app based on model prefix (before the first '.')
            # Note: this is a heuristic, but matches the user's expectation (achat/purchase, sale, stock, account, etc.)
            request.env.cr.execute("""
                WITH access_rows AS (
                    SELECT
                        im.model AS model,
                        split_part(im.model, '.', 1) AS prefix,
                        ama.perm_read,
                        ama.perm_create,
                        ama.perm_write,
                        ama.perm_unlink
                    FROM ir_model_access ama
                    JOIN ir_model im ON im.id = ama.model_id
                    WHERE (ama.group_id IS NULL OR ama.group_id IN %(group_ids)s)
                ),
                mapped AS (
                    SELECT
                        CASE
                            WHEN prefix IN ('purchase') THEN 'Achats'
                            WHEN prefix IN ('sale') THEN 'Vente'
                            WHEN prefix IN ('stock') THEN 'Inventaire'
                            WHEN prefix IN ('account') THEN 'Comptabilité'
                            WHEN prefix IN ('hr') THEN 'Employés'
                            WHEN prefix IN ('pos') THEN 'Point de vente'
                            WHEN prefix IN ('crm') THEN 'CRM'
                            WHEN prefix IN ('project') THEN 'Projet'
                            WHEN prefix IN ('mrp') THEN 'Fabrication'
                            WHEN prefix IN ('website') THEN 'Site web'
                            WHEN prefix IN ('mail') THEN 'Discussion'
                            WHEN prefix IN ('calendar') THEN 'Calendrier'
                            WHEN prefix IN ('base') THEN 'Administration'
                            ELSE 'Autres'
                        END AS app,
                        perm_read,
                        perm_create,
                        perm_write,
                        perm_unlink,
                        model
                    FROM access_rows
                )
                SELECT
                    app,
                    BOOL_OR(perm_read) AS can_read,
                    BOOL_OR(perm_create) AS can_create,
                    BOOL_OR(perm_write) AS can_write,
                    BOOL_OR(perm_unlink) AS can_unlink,
                    COUNT(DISTINCT model) AS models_count
                FROM mapped
                GROUP BY app
                ORDER BY app
            """, params)

            rows = []
            for r in request.env.cr.dictfetchall():
                rows.append({
                    'app': r['app'],
                    'view': bool(r['can_read']),
                    'create': bool(r['can_create']),
                    'modify': bool(r['can_write']),
                    'delete': bool(r['can_unlink']),
                    'models_count': int(r['models_count'] or 0),
                })

            return {'success': True, 'rows': rows}
        except Exception as e:
            _logger.error("Error getting user access rights summary: %s", str(e))
            return {'success': False, 'error': str(e)}

    @http.route('/dashboard/update_model_access_rule', type='json', auth='user', methods=['POST'])
    def update_model_access_rule(self, access_id=None, perm_read=None, perm_create=None, perm_write=None, perm_unlink=None, **kwargs):
        """Update an ir.model.access record permissions.

        Security:
            - Only system administrators (base.group_system).
        """
        try:
            if not request.env.user.has_group('base.group_system'):
                return {'success': False, 'error': 'Only administrators can modify access rights.'}
            if not access_id:
                return {'success': False, 'error': 'Missing access_id'}

            access = request.env['ir.model.access'].sudo().browse(int(access_id))
            if not access.exists():
                return {'success': False, 'error': 'Access rule not found'}

            vals = {}
            # Only update provided fields
            if perm_read is not None:
                vals['perm_read'] = bool(perm_read)
            if perm_create is not None:
                vals['perm_create'] = bool(perm_create)
            if perm_write is not None:
                vals['perm_write'] = bool(perm_write)
            if perm_unlink is not None:
                vals['perm_unlink'] = bool(perm_unlink)

            if not vals:
                return {'success': True}

            access.write(vals)
            return {'success': True}
        except Exception as e:
            _logger.error("Error updating model access rule: %s", str(e))
            return {'success': False, 'error': str(e)}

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

    @http.route('/dashboard/search_session_logs', type='json', auth='user', methods=['POST'])
    def search_session_logs(self, search_term='', offset=0, limit=50, **kwargs):
        """Advanced search for session logs by user name
        
        Args:
            search_term: User/employee name to search for
            offset: Pagination offset
            limit: Number of records per page (default 50)
        
        Returns:
            dict: {
                'success': bool,
                'data': list of session log records,
                'total': int total count,
                'offset': int current offset,
                'limit': int current limit
            }
        """
        try:
            from datetime import datetime, timedelta
            
            domain = []
            
            # Build search domain based on search_term
            if search_term:
                # Search in user name (from mail.message author_id or res.users)
                # Try to find users matching the search term
                users = request.env['res.users'].search([
                    '|', ('name', 'ilike', search_term),
                    ('login', 'ilike', search_term)
                ])
                user_ids = users.ids if users else []
                
                if user_ids:
                    # Search in mail.message for messages by these users
                    domain = ['|', 
                        ('author_id', 'in', user_ids),
                        ('subject', 'ilike', search_term)
                    ]
                else:
                    # If no users found, search in message subject/body
                    domain = [
                        '|', ('subject', 'ilike', search_term),
                        ('body', 'ilike', search_term)
                    ]
            
            # Get total count first (for pagination)
            total = request.env['mail.message'].search_count(domain) if domain else 0
            
            # Get paginated results
            logs = request.env['mail.message'].search(
                domain,
                order='date desc',
                limit=limit,
                offset=offset
            )
            
            # Format results
            results = []
            for log in logs:
                results.append({
                    'id': log.id,
                    'name': log.author_id.name if log.author_id else 'System',
                    'user_id': log.author_id.id if log.author_id else None,
                    'func': log.model or 'N/A',
                    'message': log.subject or (log.body[:100] + '...' if log.body and len(log.body) > 100 else (log.body or 'N/A')),
                    'date': log.date.isoformat() if log.date else None,
                    'date_display': log.date.strftime('%Y-%m-%d %H:%M:%S') if log.date else 'N/A',
                    'path': f"{log.model} (ID: {log.res_id or 'N/A'})" if log.model else 'N/A',
                })
            
            return {
                'success': True,
                'data': results,
                'total': total,
                'offset': offset,
                'limit': limit,
            }
        except Exception as e:
            _logger.error("Error searching session logs: %s", str(e))
            return {'error': str(e), 'success': False}

    @http.route('/dashboard/search_pos_sessions', type='json', auth='user', methods=['POST'])
    def search_pos_sessions(self, user_id=None, config_id=None, search_term='', 
                           state=None, offset=0, limit=50, **kwargs):
        """Advanced search for POS sessions by user and config
        
        Args:
            user_id: Filter by specific user ID
            config_id: Filter by specific POS config ID
            search_term: General search term (searches in user name and config name)
            state: Filter by session state (opened/closed)
            offset: Pagination offset
            limit: Number of records per page (default 50)
        
        Returns:
            dict: {
                'success': bool,
                'data': list of POS session records,
                'total': int total count,
                'offset': int current offset,
                'limit': int current limit
            }
        """
        try:
            from datetime import datetime
            # Check if POS module is installed
            if 'pos.session' not in request.env:
                return {
                    'success': True,
                    'data': [],
                    'total': 0,
                    'offset': offset,
                    'limit': limit,
                }
            
            domain = []
            
            # Build domain based on filters
            if user_id:
                domain.append(('user_id', '=', int(user_id)))
            
            if config_id:
                domain.append(('config_id', '=', int(config_id)))
            
            if state:
                domain.append(('state', '=', state))
            
            # If search_term provided, search in user name and config name
            if search_term:
                # Find users matching search term
                users = request.env['res.users'].search([
                    '|', ('name', 'ilike', search_term),
                    ('login', 'ilike', search_term)
                ])
                user_ids = users.ids if users else []
                
                # Find configs matching search term
                configs = request.env['pos.config'].search([
                    ('name', 'ilike', search_term)
                ])
                config_ids = configs.ids if configs else []
                
                # Build OR domain for search
                search_domain = []
                if user_ids:
                    search_domain.append(('user_id', 'in', user_ids))
                if config_ids:
                    search_domain.append(('config_id', 'in', config_ids))
                if search_domain:
                    domain.append('|' if len(search_domain) > 1 else '&')
                    domain.extend(search_domain)
            
            # Get total count first (for pagination)
            total = request.env['pos.session'].search_count(domain)
            
            # Get paginated results
            sessions = request.env['pos.session'].search(
                domain,
                order='start_at desc',
                limit=limit,
                offset=offset
            )
            
            # Format results
            results = []
            for session in sessions:
                # Calculate duration
                duration = None
                if session.start_at:
                    end_time = session.stop_at or datetime.now()
                    if isinstance(end_time, str):
                        end_time = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                    if isinstance(session.start_at, str):
                        start_time = datetime.fromisoformat(session.start_at.replace('Z', '+00:00'))
                    else:
                        start_time = session.start_at
                    duration = (end_time - start_time).total_seconds() / 3600  # hours
                
                results.append({
                    'id': session.id,
                    'name': session.name or 'N/A',
                    'user_id': session.user_id.id if session.user_id else None,
                    'user_name': session.user_id.name if session.user_id else 'Unknown',
                    'user_avatar': session.user_id.avatar_128 if session.user_id and hasattr(session.user_id, 'avatar_128') else None,
                    'config_id': session.config_id.id if session.config_id else None,
                    'config_name': session.config_id.name if session.config_id else 'Unknown',
                    'state': session.state or 'N/A',
                    'state_display': session.state.capitalize() if session.state else 'N/A',
                    'start_at': session.start_at.isoformat() if session.start_at else None,
                    'start_at_display': session.start_at.strftime('%Y-%m-%d %H:%M:%S') if session.start_at else 'N/A',
                    'stop_at': session.stop_at.isoformat() if session.stop_at else None,
                    'stop_at_display': session.stop_at.strftime('%Y-%m-%d %H:%M:%S') if session.stop_at else 'N/A',
                    'balance': session.cash_register_balance_end_real or 0,
                    'balance_start': session.cash_register_balance_start or 0,
                    'duration': round(duration, 2) if duration else None,
                    'order_count': len(session.order_ids) if hasattr(session, 'order_ids') else 0,
                })
            
            return {
                'success': True,
                'data': results,
                'total': total,
                'offset': offset,
                'limit': limit,
            }
        except Exception as e:
            _logger.error("Error searching POS sessions: %s", str(e))
            return {'error': str(e), 'success': False}

    @http.route('/dashboard/get_pos_configs', type='json', auth='user', methods=['POST'])
    def get_pos_configs(self, **kwargs):
        """Get list of POS configurations for dropdown"""
        try:
            if 'pos.config' not in request.env:
                return {'success': True, 'data': []}
            
            configs = request.env['pos.config'].search([], order='name')
            return {
                'success': True,
                'data': [{
                    'id': c.id,
                    'name': c.name,
                } for c in configs]
            }
        except Exception as e:
            _logger.error("Error getting POS configs: %s", str(e))
            return {'error': str(e), 'success': False}

    @http.route('/dashboard/get_notifications', type='json', auth='user', methods=['POST'])
    def get_notifications(self, **kwargs):
        """Get notifications and alerts for the current user"""
        try:
            notifications = []
            alerts = []
            
            # Get POS session alerts
            try:
                pos_alerts = request.env['pos.session.alert'].sudo().search([
                    ('is_resolved', '=', False)
                ], order='severity desc, create_date desc', limit=20)
                
                for alert in pos_alerts:
                    alerts.append({
                        'id': alert.id,
                        'name': alert.name,
                        'message': alert.message,
                        'severity': alert.severity,
                        'create_date': alert.create_date.isoformat() if alert.create_date else None,
                        'session_id': alert.session_id.id if alert.session_id else None,
                    })
            except:
                pass
            
            # Get user-specific notifications (can be extended)
            # For now, return alerts as notifications too
            notifications = alerts.copy()
            
            return {
                'success': True,
                'notifications': notifications,
                'alerts': alerts,
            }
        except Exception as e:
            _logger.error("Error getting notifications: %s", str(e))
            return {'success': False, 'error': str(e)}

    @http.route('/dashboard/mark_notification_read', type='json', auth='user', methods=['POST'])
    def mark_notification_read(self, notification_id=None, **kwargs):
        """Mark a notification as read"""
        try:
            if notification_id:
                # Mark POS alert as resolved if it's an alert
                try:
                    alert = request.env['pos.session.alert'].sudo().browse(notification_id)
                    if alert.exists():
                        alert.is_resolved = True
                        alert.resolved_by = request.env.user.id
                        alert.resolved_date = fields.Datetime.now()
                except:
                    pass
            
            return {'success': True}
        except Exception as e:
            _logger.error("Error marking notification as read: %s", str(e))
            return {'success': False, 'error': str(e)}

    @http.route('/dashboard/mark_all_notifications_read', type='json', auth='user', methods=['POST'])
    def mark_all_notifications_read(self, **kwargs):
        """Mark all notifications as read"""
        try:
            # Mark all unresolved alerts as resolved
            try:
                alerts = request.env['pos.session.alert'].sudo().search([
                    ('is_resolved', '=', False)
                ])
                alerts.write({
                    'is_resolved': True,
                    'resolved_by': request.env.user.id,
                    'resolved_date': fields.Datetime.now(),
                })
            except:
                pass
            
            return {'success': True}
        except Exception as e:
            _logger.error("Error marking all notifications as read: %s", str(e))
            return {'success': False, 'error': str(e)}

    @http.route('/dashboard/get_customer_analytics', type='json', auth='user', methods=['POST'])
    def get_customer_analytics(self, **kwargs):
        """Get comprehensive customer analytics including CLV, segmentation, retention"""
        try:
            Partner = request.env['res.partner']
            SaleOrder = request.env['sale.order']
            
            # Get all customers with orders (optimized limit)
            customers = Partner.search([
                ('customer_rank', '>', 0)
            ], limit=2000)
            
            # Get all orders for these customers (optimized limit)
            orders = SaleOrder.search([
                ('partner_id', 'in', customers.ids),
                ('state', 'in', ['sale', 'done'])
            ], limit=5000)
            
            # Calculate CLV metrics
            customer_data = {}
            total_revenue = 0
            total_customers = 0
            
            for order in orders:
                partner_id = order.partner_id.id
                if partner_id not in customer_data:
                    customer_data[partner_id] = {
                        'id': partner_id,
                        'name': order.partner_id.name,
                        'total_revenue': 0,
                        'orders_count': 0,
                        'first_order_date': order.date_order,
                        'last_order_date': order.date_order,
                    }
                
                customer_data[partner_id]['total_revenue'] += order.amount_total or 0
                customer_data[partner_id]['orders_count'] += 1
                
                if order.date_order < customer_data[partner_id]['first_order_date']:
                    customer_data[partner_id]['first_order_date'] = order.date_order
                if order.date_order > customer_data[partner_id]['last_order_date']:
                    customer_data[partner_id]['last_order_date'] = order.date_order
                
                total_revenue += order.amount_total or 0
            
            # Calculate CLV for each customer
            now = fields.Datetime.now()
            clv_list = []
            for partner_id, data in customer_data.items():
                # Simple CLV calculation: total revenue / customer age in months
                first_order = data['first_order_date']
                if isinstance(first_order, str):
                    first_order = fields.Datetime.from_string(first_order)
                months_active = max(1, (now - first_order).days / 30.0)
                clv = data['total_revenue'] / months_active
                
                # Format last_order_date properly
                last_order_str = 'N/A'
                if data['last_order_date']:
                    if isinstance(data['last_order_date'], str):
                        last_order_str = data['last_order_date'].split(' ')[0]
                    else:
                        last_order_str = data['last_order_date'].strftime('%Y-%m-%d')
                
                clv_list.append({
                    'id': partner_id,
                    'name': data['name'],
                    'clv': clv,
                    'total_revenue': data['total_revenue'],
                    'orders_count': data['orders_count'],
                    'avg_order_value': data['total_revenue'] / max(1, data['orders_count']),
                    'last_order_date': last_order_str,
                    'first_order_date': first_order,  # Store for later use
                })
            
            # Calculate average CLV
            average_clv = sum(c['clv'] for c in clv_list) / len(clv_list) if clv_list else 0
            total_clv = sum(c['clv'] for c in clv_list)
            
            # Top CLV customers
            top_clv_customers = sorted(clv_list, key=lambda x: x['clv'], reverse=True)[:20]
            
            # Customer Segmentation
            vip_threshold = average_clv * 2
            regular_threshold = average_clv * 0.5
            
            segmentation = {
                'vip': {'count': 0, 'revenue': 0, 'percentage': 0},
                'regular': {'count': 0, 'revenue': 0, 'percentage': 0},
                'new': {'count': 0, 'revenue': 0, 'percentage': 0},
                'atRisk': {'count': 0, 'revenue': 0, 'percentage': 0},
            }
            
            # Check for at-risk customers (no order in last 90 days)
            days_ago_90 = now - timedelta(days=90)
            
            for customer in clv_list:
                # Get last order date from original data
                partner_id = customer['id']
                if partner_id in customer_data:
                    last_order_dt = customer_data[partner_id]['last_order_date']
                    if isinstance(last_order_dt, str):
                        last_order_dt = fields.Datetime.from_string(last_order_dt)
                    is_at_risk = last_order_dt and last_order_dt < days_ago_90
                else:
                    is_at_risk = False
                
                if customer['clv'] >= vip_threshold:
                    segment = 'vip'
                elif customer['clv'] >= regular_threshold:
                    segment = 'regular'
                elif customer['orders_count'] == 1:
                    segment = 'new'
                else:
                    segment = 'regular'
                
                if is_at_risk:
                    segment = 'atRisk'
                
                segmentation[segment]['count'] += 1
                segmentation[segment]['revenue'] += customer['total_revenue']
                customer['segment'] = segment
            
            total_customers = len(clv_list)
            for segment in segmentation:
                if total_customers > 0:
                    segmentation[segment]['percentage'] = (segmentation[segment]['count'] / total_customers) * 100
            
            # Retention Metrics
            repeat_customers = sum(1 for c in clv_list if c['orders_count'] > 1)
            repeat_purchase_rate = (repeat_customers / total_customers * 100) if total_customers > 0 else 0
            
            # Churn rate (customers with no order in last 90 days)
            churned_customers = sum(1 for c in clv_list if c.get('segment') == 'atRisk')
            churn_rate = (churned_customers / total_customers * 100) if total_customers > 0 else 0
            
            # Average orders per customer
            avg_orders = sum(c['orders_count'] for c in clv_list) / total_customers if total_customers > 0 else 0
            
            # Retention by Cohort (simplified - by first order month)
            cohort_data = {}
            for customer in clv_list:
                first_order = customer.get('first_order_date', now)
                if isinstance(first_order, str):
                    first_order = fields.Datetime.from_string(first_order)
                cohort_key = first_order.strftime('%Y-%m')
                
                if cohort_key not in cohort_data:
                    cohort_data[cohort_key] = {'total': 0, 'active': 0}
                
                cohort_data[cohort_key]['total'] += 1
                if customer.get('segment') != 'atRisk':
                    cohort_data[cohort_key]['active'] += 1
            
            retention_by_cohort = []
            for cohort, data in sorted(cohort_data.items()):
                rate = (data['active'] / data['total'] * 100) if data['total'] > 0 else 0
                retention_by_cohort.append({
                    'cohort': cohort,
                    'rate': rate,
                    'total': data['total'],
                    'active': data['active'],
                })
            
            # Acquisition Trends (last 12 months)
            acquisition_trends = []
            for i in range(12):
                month_date = now - timedelta(days=30 * i)
                month_key = month_date.strftime('%Y-%m')
                count = 0
                for c in clv_list:
                    first_order = c.get('first_order_date', now)
                    if isinstance(first_order, str):
                        first_order = fields.Datetime.from_string(first_order)
                    if first_order.strftime('%Y-%m') == month_key:
                        count += 1
                acquisition_trends.insert(0, {
                    'period': month_key,
                    'count': count,
                })
            
            return {
                'success': True,
                'clv_metrics': {
                    'averageCLV': average_clv,
                    'totalCLV': total_clv,
                    'topCLVCustomers': top_clv_customers,
                },
                'segmentation': segmentation,
                'retention': {
                    'churnRate': churn_rate,
                    'repeatPurchaseRate': repeat_purchase_rate,
                    'averageOrdersPerCustomer': avg_orders,
                    'retentionByCohort': retention_by_cohort,
                },
                'acquisition_trends': acquisition_trends,
                'top_customers': top_clv_customers[:15],
                'cohorts': retention_by_cohort,
            }
        except Exception as e:
            _logger.error("Error getting customer analytics: %s", str(e))
            return {'success': False, 'error': str(e)}

    @http.route('/dashboard/update_widget_target', type='json', auth='user', methods=['POST'])
    def update_widget_target(self, widget_id=None, target=None, **kwargs):
        """Update widget target value"""
        try:
            if not widget_id:
                return {'error': 'Widget ID required'}
            
            widget = request.env['dashboard.widget'].browse(widget_id)
            if not widget.exists():
                return {'error': 'Widget not found'}
            
            # Check access rights
            if not request.env.user.has_group('ult_dashboard_module.group_dashboard_manager'):
                return {'error': 'Access denied'}
            
            widget.write({'kpi_target': target})
            return {'success': True, 'message': 'Target updated successfully'}
            
        except Exception as e:
            _logger.error("Error updating widget target: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/update_widget_name', type='json', auth='user', methods=['POST'])
    def update_widget_name(self, widget_id=None, name=None, **kwargs):
        """Update widget name"""
        try:
            if not widget_id or not name:
                return {'error': 'Widget ID and name required'}
            
            widget = request.env['dashboard.widget'].browse(widget_id)
            if not widget.exists():
                return {'error': 'Widget not found'}
            
            widget.sudo().write({'name': name})
            return {'success': True, 'message': 'Widget name updated'}
        except Exception as e:
            _logger.error("Error updating widget name: %s", str(e))
            return {'error': str(e)}

    @http.route('/dashboard/update_dashboard_settings', type='json', auth='user', methods=['POST'])
    def update_dashboard_settings(self, settings=None, **kwargs):
        """Update dashboard settings (name, auto-refresh, etc.)
        
        Args:
            settings: Dictionary containing dashboard settings:
                - name: Dashboard name
                - autoRefresh: Boolean for auto-refresh
                - refreshInterval: Refresh interval in seconds
                - defaultDateRange: Default date range preset
                - maxDataLimit: Maximum data rows per query
                - showNotifications: Boolean for notifications
                - compactMode: Boolean for compact mode
        """
        try:
            if not settings:
                return {'error': 'Settings required'}
            
            # Store settings in user preferences or dashboard model
            # For now, we'll just validate and return success
            # In a full implementation, you'd save to a dashboard model or user preferences
            
            # Validate settings
            valid_settings = {
                'name': settings.get('name', 'Ultimate Dashboard'),
                'autoRefresh': bool(settings.get('autoRefresh', False)),
                'refreshInterval': max(10, min(3600, int(settings.get('refreshInterval', 60)))),
                'defaultDateRange': settings.get('defaultDateRange', 'last30days'),
                'maxDataLimit': max(100, min(10000, int(settings.get('maxDataLimit', 1000)))),
                'showNotifications': bool(settings.get('showNotifications', True)),
                'compactMode': bool(settings.get('compactMode', False)),
            }
            
            # TODO: Save to database if dashboard model exists
            # For now, settings are stored in localStorage on client side
            
            _logger.info("Dashboard settings updated: %s", valid_settings)
            return {'success': True, 'message': 'Dashboard settings saved', 'settings': valid_settings}
        except Exception as e:
            _logger.error("Error updating dashboard settings: %s", str(e))
            return {'error': str(e)}
            
            widget = request.env['dashboard.widget'].browse(widget_id)
            if not widget.exists():
                return {'error': 'Widget not found'}
            
            # Check access rights
            if not request.env.user.has_group('ult_dashboard_module.group_dashboard_manager'):
                return {'error': 'Access denied'}
            
            widget.write({'name': name})
            return {'success': True, 'message': 'Widget name updated successfully'}
            
        except Exception as e:
            _logger.error("Error updating widget name: %s", str(e))
            return {'error': str(e)}
