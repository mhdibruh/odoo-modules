/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, onMounted, onWillUnmount, useState, useRef, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardChart } from "./dashboard_charts";
import { DashboardTable } from "./dashboard_tables";
import { DashboardUtils } from "./dashboard_utils";
import { SalesPosKPIWidget } from "./sales_pos_kpi_widget";
import { MarginsKPIWidget } from "./margins_kpi_widget";
import { PricelistControlWidget } from "./pricelist_control_widget";
import { CashPaymentsWidget } from "./cash_payments_widget";
import { SystemHealthWidget } from "./system_health_widget";
import { UsersDashboard } from "./users_dashboard";
import { ProductsDashboard } from "./products_dashboard";
import { OrdersDashboard } from "./orders_dashboard";
import { InventoryDashboard } from "./inventory_dashboard";
import { CustomerAnalyticsDashboard } from "./customer_analytics_dashboard";
import { GlobalSearchBar } from "./global_search_bar";
import { DateRangeFilter } from "./date_range_filter";
import { ExportUtils } from "./export_utils";
import { NotificationsCenter } from "./notifications_center";
import { QuickActionsPanel } from "./quick_actions_panel";

// Make DashboardUtils available globally for templates
window.DashboardUtils = DashboardUtils;

// Register KPI layout templates
// In Odoo 16, templates need to be registered with the templates registry
let templateRegistry;
try {
    templateRegistry = registry.category("templates");
} catch (e) {
    // If templates registry doesn't exist, create it
    templateRegistry = registry.category("templates");
    console.log("Template registry initialized");
}
templateRegistry.add("ult_dashboard.KPILayout1", xml`
    <div class="ult_kpi_tile ult_kpi_layout_1">
        <div class="ult_kpi_header">
            <span class="ult_kpi_title" t-esc="widget.name"/>
        </div>
        <div class="ult_kpi_content">
            <div class="ult_kpi_main_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_value || widget.kpi_average || 0) : DashboardUtils.formatNumber(widget.kpi_value || widget.kpi_average || 0, 0)"/>
        </div>
        <div class="ult_kpi_footer" t-if="widget.kpi_target">
            <span class="ult_kpi_target_label">vs Target </span>
            <span class="ult_kpi_target_value" t-esc="DashboardUtils.isInfinity(widget.kpi_target) ? '∞' : (widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_target) : DashboardUtils.formatNumber(widget.kpi_target, 0))"/>
        </div>
    </div>
`);

templateRegistry.add("ult_dashboard.KPILayout2", xml`
    <div class="ult_kpi_tile ult_kpi_layout_2">
        <div class="ult_kpi_header">
            <span class="ult_kpi_title" t-esc="widget.name"/>
        </div>
        <div class="ult_kpi_content">
            <div class="ult_kpi_list_grouped" t-attf-id="kpi_list_2_#{widget.id}">
                <!-- List items will be loaded via JS -->
            </div>
        </div>
    </div>
`);

templateRegistry.add("ult_dashboard.KPILayout3", xml`
    <div class="ult_kpi_tile ult_kpi_layout_3">
        <div class="ult_kpi_header">
            <span class="ult_kpi_title" t-esc="widget.name"/>
        </div>
        <div class="ult_kpi_content">
            <div class="ult_kpi_previous">
                <span class="ult_kpi_label">Previous: </span>
                <span class="ult_kpi_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_previous || 0) : DashboardUtils.formatNumber(widget.kpi_previous || 0, 0)"/>
            </div>
            <div class="ult_kpi_current">
                <span class="ult_kpi_label">Current: </span>
                <span class="ult_kpi_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_value || 0) : DashboardUtils.formatNumber(widget.kpi_value || 0, 0)"/>
            </div>
            <div class="ult_kpi_sum">
                <span class="ult_kpi_label">Sum: </span>
                <span class="ult_kpi_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_sum || 0) : DashboardUtils.formatNumber(widget.kpi_sum || 0, 0)"/>
            </div>
        </div>
    </div>
`);

templateRegistry.add("ult_dashboard.KPILayout4", xml`
    <div class="ult_kpi_tile ult_kpi_layout_4">
        <div class="ult_kpi_header">
            <span class="ult_kpi_title" t-esc="widget.name"/>
        </div>
        <div class="ult_kpi_content">
            <div class="ult_kpi_sum">
                <span class="ult_kpi_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_sum || 0) : DashboardUtils.formatNumber(widget.kpi_sum || 0, 0)"/>
            </div>
            <div class="ult_kpi_count">
                <span class="ult_kpi_value" t-esc="DashboardUtils.formatNumber(widget.kpi_count || 0, 0)"/>
            </div>
        </div>
    </div>
`);

templateRegistry.add("ult_dashboard.KPILayout5", xml`
    <div class="ult_kpi_tile ult_kpi_layout_5">
        <div class="ult_kpi_header">
            <span class="ult_kpi_title" t-esc="widget.name"/>
        </div>
        <div class="ult_kpi_content">
            <div class="ult_kpi_list_ungrouped" t-attf-id="kpi_list_5_#{widget.id}">
                <!-- List items will be loaded via JS -->
            </div>
        </div>
    </div>
`);

templateRegistry.add("ult_dashboard.KPILayout6", xml`
    <div class="ult_kpi_tile ult_kpi_layout_6">
        <div class="ult_kpi_header">
            <span class="ult_kpi_title" t-esc="widget.name"/>
        </div>
        <div class="ult_kpi_content">
            <div class="ult_kpi_list_compact" t-attf-id="kpi_list_6_#{widget.id}">
                <!-- Compact list items will be loaded via JS -->
            </div>
        </div>
    </div>
`);

templateRegistry.add("ult_dashboard.KPILayout7", xml`
    <div class="ult_kpi_tile ult_kpi_layout_7">
        <div class="ult_kpi_header">
            <span class="ult_kpi_title" t-esc="widget.name"/>
        </div>
        <div class="ult_kpi_content">
            <div class="ult_kpi_list_detailed" t-attf-id="kpi_list_7_#{widget.id}">
                <!-- Detailed list items will be loaded via JS -->
            </div>
        </div>
    </div>
`);

console.log("🚀 Dashboard controller module loaded - all imports successful");

/**
 * Main Dashboard Controller Component
 */
export class DashboardController extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.rpc = useService("rpc");
        this.abortControllers = new Map(); // For request cancellation
        this.state = useState({
            widgets: [],
            loading: true,
            kpiWidgets: [],
            chartSizes: {}, // Store custom chart sizes: { widgetId: 'half'|'full'|'third' },
            chartWidgets: [],
            tableWidgets: [],
            currentView: 'dashboard', // 'dashboard' | 'users' | 'products' | 'orders' | 'inventory' | 'customers' | 'settings'
            widgetOrder: [], // For drag-and-drop customization
            hiddenWidgets: new Set(), // For show/hide functionality
            hiddenValues: new Set(), // For show/hide data values functionality
            quickAccessMenuOpen: false,
            editMode: false, // Instant edit mode flag
            editingWidgetId: null, // Currently editing widget ID
            theme: 'light', // Theme: 'light', 'dark', 'blue', 'purple'
            dateRange: {
                period: 'today',
                startDate: null,
                endDate: null,
            },
            // Settings panel
            settingsPanelOpen: false,
            dashboardSettings: {
                name: 'Ultimate Dashboard',
                autoRefresh: false,
                refreshInterval: 60, // seconds
                defaultDateRange: 'last30days',
                maxDataLimit: 1000,
                showNotifications: true,
                compactMode: false,
            },
        });

        this.kpiGridRef = useRef("kpi_grid");
        this.chartsGridRef = useRef("charts_grid");
        this.tablesGridRef = useRef("tables_grid");
        this.quickAccessRef = useRef("quick_access");

        onMounted(() => {
            // Prevent any automatic action execution on mount
            if (this.props && this.props.action) {
                // Silently ignore action in props
            }
            
            // Load saved widget preferences (synchronous, fast)
            this.loadWidgetPreferences();
            
            // Load dashboard settings
            this.loadDashboardSettings();
            
            // Load theme on mount
            this.loadTheme();
            
            // Close quick access menu when clicking outside
            document.addEventListener('click', this.handleClickOutside.bind(this));
            
            // Use requestIdleCallback for non-critical operations
            if (window.requestIdleCallback) {
                requestIdleCallback(() => {
                    // Load dashboard data when browser is idle
                    this.loadDashboard();
                }, { timeout: 2000 });
            } else {
                // Fallback for browsers without requestIdleCallback
                setTimeout(() => {
                    this.loadDashboard();
                }, 100);
            }
            
            // Defer drag-and-drop initialization until after initial render
            if (window.requestIdleCallback) {
                requestIdleCallback(() => {
                    this.initializeDragAndDrop();
                }, { timeout: 3000 });
            } else {
                setTimeout(() => {
                    this.initializeDragAndDrop();
                }, 2000);
            }
            
            // Force full width for dashboard and parent containers
            setTimeout(() => {
                this.ensureFullWidth();
            }, 100);
        });
        
        onWillUnmount(() => {
            document.removeEventListener('click', this.handleClickOutside.bind(this));
            // Clean up debounce timers
            if (this._dateRangeChangeDebounce) {
                clearTimeout(this._dateRangeChangeDebounce);
            }
            // Cancel all pending requests
            this.cancelPendingRequests();
        });
    }
    
    /**
     * Ensure dashboard and parent containers use full width
     * Overrides Odoo's default container width constraints
     */
    ensureFullWidth() {
        const container = document.querySelector('.ult_dashboard_container');
        if (!container) return;
        
        // Find and override parent containers
        let parent = container.parentElement;
        const containersToOverride = [];
        
        while (parent && parent !== document.body) {
            if (parent.classList.contains('o_action_manager') ||
                parent.classList.contains('o_action') ||
                parent.classList.contains('o_view_manager') ||
                parent.classList.contains('o_view_manager_content') ||
                parent.classList.contains('o_content') ||
                parent.classList.contains('o_main_content')) {
                containersToOverride.push(parent);
            }
            parent = parent.parentElement;
        }
        
        // Override width constraints on parent containers
        containersToOverride.forEach(el => {
            el.style.maxWidth = 'none';
            el.style.width = '100%';
            el.style.paddingLeft = '0';
            el.style.paddingRight = '0';
            el.style.marginLeft = '0';
            el.style.marginRight = '0';
        });
        
        // Ensure dashboard container itself is full width
        container.style.width = '100%';
        container.style.maxWidth = 'none';
        container.style.minWidth = '100%';
        container.style.marginLeft = '0';
        container.style.marginRight = '0';
        
        // Force full width on dashboard children
        const content = container.querySelector('.ult_dashboard_content');
        if (content) {
            content.style.width = '100%';
            content.style.maxWidth = 'none';
        }
    }
    
    /**
     * Cancel pending requests to prevent memory leaks and unnecessary work
     */
    cancelPendingRequests(key = null) {
        if (key) {
            const controller = this.abortControllers.get(key);
            if (controller) {
                controller.abort();
                this.abortControllers.delete(key);
            }
        } else {
            // Cancel all pending requests
            this.abortControllers.forEach((controller) => {
                controller.abort();
            });
            this.abortControllers.clear();
        }
    }
    
    async drillDown(widget) {
        // Drill-down to detailed view based on widget configuration
        try {
            if (!widget.drill_down_model || !widget.drill_down_domain) {
                console.warn("No drill-down configuration for widget:", widget.name);
                return;
            }
            
            const domain = typeof widget.drill_down_domain === 'string' 
                ? JSON.parse(widget.drill_down_domain) 
                : widget.drill_down_domain;
            
            await this.action.doAction({
                type: 'ir.actions.act_window',
                name: widget.drill_down_name || widget.name,
                res_model: widget.drill_down_model,
                views: widget.drill_down_views || [[false, 'tree'], [false, 'form']],
                domain: domain,
                target: 'current',
            });
        } catch (error) {
            console.error("Error in drill-down:", error);
        }
    }

    async loadDashboard() {
        try {
            this.state.loading = true;
            
            // Load default dashboard or first available dashboard
            const dashboards = await this.orm.searchRead(
                "dashboard.dashboard",
                [["active", "=", true]],
                ["id", "name", "widget_ids"],
                { limit: 1 }
            );

            if (dashboards.length > 0) {
                const dashboard = dashboards[0];
                await this.loadWidgets(dashboard.id);
            } else {
                // Create sample widgets if no dashboard exists
                console.log("No dashboard found, using sample widgets");
                await this.createSampleWidgets();
            }
            
            // Apply saved chart sizes after widgets are loaded
            setTimeout(() => {
                this.applyChartSizes();
            }, 200);
        } catch (error) {
            console.error("Error loading dashboard:", error);
            // Fall back to sample widgets if there's an error
            console.log("Falling back to sample widgets due to error");
            await this.createSampleWidgets();
            // Apply saved chart sizes after widgets are loaded
            setTimeout(() => {
                this.applyChartSizes();
            }, 200);
        } finally {
            this.state.loading = false;
        }
    }

    async loadWidgets(dashboardId) {
        try {
            const widgets = await this.orm.searchRead(
                "dashboard.widget",
                [["dashboard_id", "=", dashboardId], ["active", "=", true]],
                [],
                { order: "sequence, id" }
            );

            this.state.widgets = widgets;
            this.categorizeWidgets(widgets);
            this.renderWidgets();
        } catch (error) {
            console.error("Error loading widgets:", error);
        }
    }

    categorizeWidgets(widgets) {
        this.state.kpiWidgets = widgets.filter(w => w.widget_type === 'kpi');
        this.state.chartWidgets = widgets.filter(w => w.widget_type === 'chart');
        this.state.tableWidgets = widgets.filter(w => w.widget_type === 'table');
    }

    renderWidgets() {
        // Widgets will be rendered by the template
        // This method can be extended for custom rendering logic
    }

    async createSampleWidgets(dateRange = null) {
        // Cancel any pending requests
        this.cancelPendingRequests('createSampleWidgets');
        
        // Get date range params (defined outside try-catch for scope)
        const dateParams = dateRange ? {
            start_date: dateRange.startDate,
            end_date: dateRange.endDate,
        } : {};
        
        // Fetch real data from database
        try {
            // Get total products count
            const productCount = await this.orm.searchCount("product.product", [["active", "=", true]]);
            console.log("📊 Real Product Count:", productCount);
            
            // Get total sale orders count
            const orderCount = await this.orm.searchCount("sale.order", []);
            console.log("📊 Real Order Count:", orderCount);
            
            // Get POS orders data with date range filter
            let posData = { current: 0, previous: 0, sum: 0 };
            try {
                let domain = [];
                
                // Add date range filter if provided
                if (dateParams.start_date && dateParams.end_date) {
                    domain.push(["date_order", ">=", dateParams.start_date]);
                    domain.push(["date_order", "<=", dateParams.end_date + " 23:59:59"]);
                }
                
                const posOrders = await this.orm.searchRead(
                    "pos.order",
                    domain,
                    ["amount_total", "date_order"],
                    { limit: 200 } // Optimized for performance
                );
                if (posOrders.length > 0) {
                    posData.sum = posOrders.reduce((sum, order) => sum + (order.amount_total || 0), 0);
                    
                    // If date range is provided, use it for current/previous calculation
                    if (dateParams.start_date && dateParams.end_date) {
                        const startDate = new Date(dateParams.start_date);
                        const endDate = new Date(dateParams.end_date);
                        const rangeDays = Math.ceil((endDate - startDate) / (1000 * 60 * 60 * 24));
                        const previousStart = new Date(startDate);
                        previousStart.setDate(previousStart.getDate() - rangeDays - 1);
                        const previousEnd = new Date(startDate);
                        previousEnd.setDate(previousEnd.getDate() - 1);
                        
                        const currentRange = posOrders.filter(o => {
                            const orderDate = new Date(o.date_order);
                            return orderDate >= startDate && orderDate <= endDate;
                        });
                        const prevRange = posOrders.filter(o => {
                            const orderDate = new Date(o.date_order);
                            return orderDate >= previousStart && orderDate <= previousEnd;
                        });
                        
                        posData.current = currentRange.reduce((sum, order) => sum + (order.amount_total || 0), 0);
                        posData.previous = prevRange.reduce((sum, order) => sum + (order.amount_total || 0), 0);
                    } else {
                        // Default: Get current month and previous month totals
                    const now = new Date();
                    const currentMonth = posOrders.filter(o => {
                        const orderDate = new Date(o.date_order);
                        return orderDate.getMonth() === now.getMonth() && orderDate.getFullYear() === now.getFullYear();
                    });
                    const prevMonth = posOrders.filter(o => {
                        const orderDate = new Date(o.date_order);
                        const prevMonthDate = new Date(now.getFullYear(), now.getMonth() - 1);
                        return orderDate.getMonth() === prevMonthDate.getMonth() && orderDate.getFullYear() === prevMonthDate.getFullYear();
                    });
                    posData.current = currentMonth.reduce((sum, order) => sum + (order.amount_total || 0), 0);
                    posData.previous = prevMonth.reduce((sum, order) => sum + (order.amount_total || 0), 0);
                    }
                }
            } catch (e) {
                console.log("POS orders not available:", e);
            }
            
            // Get sale orders revenue with date range filter
            let revenueData = { sum: 0, count: 0 };
            try {
                let domain = [["state", "in", ["sale", "done"]]];
                
                // Add date range filter if provided
                if (dateParams.start_date && dateParams.end_date) {
                    domain.push(["date_order", ">=", dateParams.start_date]);
                    domain.push(["date_order", "<=", dateParams.end_date + " 23:59:59"]);
                }
                
                const saleOrders = await this.orm.searchRead(
                    "sale.order",
                    domain,
                    ["amount_total", "date_order"],
                    { limit: 200 } // Optimized for performance
                );
                revenueData.count = saleOrders.length;
                revenueData.sum = saleOrders.reduce((sum, order) => sum + (order.amount_total || 0), 0);
            } catch (e) {
                console.log("Sale orders not available:", e);
            }
            
            const avgOrderValue = revenueData.count > 0 ? revenueData.sum / revenueData.count : 0;
            
            console.log("📊 Final Data Summary:", {
                products: productCount,
                orders: orderCount,
                posCurrent: posData.current,
                posPrevious: posData.previous,
                revenueSum: revenueData.sum,
                revenueCount: revenueData.count,
                avgOrderValue: avgOrderValue
            });
            
            // Create widgets with real data
        this.state.kpiWidgets = [
            {
                id: 1,
                    name: "Total Products",
                widget_type: "kpi",
                kpi_layout: "layout_1",
                    kpi_value: productCount || 0,
                    kpi_target: null,
                    isCurrency: false,
            },
            {
                id: 2,
                    name: "Total Orders",
                    widget_type: "kpi",
                    kpi_layout: "layout_1",
                    kpi_value: orderCount || 0,
                    kpi_target: null,
                    isCurrency: false,
                },
                {
                    id: 3,
                    name: "POS Sales",
                    widget_type: "kpi",
                    kpi_layout: "layout_3",
                    kpi_value: posData.current,
                    kpi_previous: posData.previous,
                    kpi_sum: posData.sum,
                    isCurrency: true,
                    showTrend: true,
                },
                {
                    id: 4,
                    name: "Revenue (Sum/Count)",
                    widget_type: "kpi",
                    kpi_layout: "layout_4",
                    kpi_sum: revenueData.sum,
                    kpi_count: revenueData.count,
                    isCurrency: true,
                },
                {
                    id: 5,
                    name: "Average Order Value",
                widget_type: "kpi",
                kpi_layout: "layout_1",
                    kpi_value: avgOrderValue,
                    kpi_average: avgOrderValue,
                    isCurrency: true,
                },
            ];
            
            // Chart and table data will be loaded by loadChartAndTableData method
            // This is deferred to improve initial load performance
        } catch (error) {
            console.error("❌ Error loading real data:", error);
            // Fallback to zeros if there's an error
            this.state.kpiWidgets = [
                {
                    id: 1,
                    name: "Total Products",
                    widget_type: "kpi",
                    kpi_layout: "layout_1",
                    kpi_value: 0,
                    isCurrency: false,
                },
                {
                    id: 2,
                    name: "Total Orders",
                    widget_type: "kpi",
                    kpi_layout: "layout_1",
                    kpi_value: 0,
                    isCurrency: false,
                },
            ];
            this.state.chartWidgets = [];
            this.state.tableWidgets = [];
        }
        
        // Defer chart and table loading
        if (window.requestIdleCallback) {
            requestIdleCallback(() => {
                this.loadChartAndTableData(dateParams);
            }, { timeout: 2000 });
        } else {
            setTimeout(() => {
                this.loadChartAndTableData(dateParams);
            }, 1000);
        }
    }

    async loadChartAndTableData(dateParams) {
        try {
            console.log("📊 Loading chart and table data (deferred)...");
            
            // Chart 1: Sales by Product Category
            let categoryChartData = { labels: [], data: [] };
            try {
                const orderLines = await this.orm.searchRead(
                    "sale.order.line",
                    [["order_id.state", "in", ["sale", "done"]]],
                    ["product_id", "price_subtotal"],
                    { limit: 50 } // Optimized for performance
                );
                
                if (orderLines.length > 0) {
                    // Get all unique product IDs
                    const productIds = [...new Set(orderLines
                        .filter(line => line.product_id && line.product_id.length >= 2)
                        .map(line => line.product_id[0])
                    )];
                    
                    if (productIds.length > 0) {
                        // Fetch all products with categories in one query (limited)
                        const products = await this.orm.searchRead(
                            "product.product",
                            [["id", "in", productIds]],
                            ["id", "categ_id"],
                            { limit: 50 } // Reduced from 100
                        );
                        
                        // Create product to category mapping
                        const productCategoryMap = {};
                        for (const product of products) {
                            if (product.categ_id) {
                                productCategoryMap[product.id] = {
                                    id: product.categ_id[0],
                                    name: product.categ_id[1] || "Uncategorized"
                                };
                            }
                        }
                        
                        // Aggregate by category
                        const categoryMap = {};
                        for (const line of orderLines) {
                            if (line.product_id && line.product_id.length >= 2) {
                                const productId = line.product_id[0];
                                const category = productCategoryMap[productId];
                                if (category) {
                                    if (!categoryMap[category.id]) {
                                        categoryMap[category.id] = { name: category.name, total: 0 };
                                    }
                                    categoryMap[category.id].total += line.price_subtotal || 0;
                                }
                            }
                        }
                        
                        const sortedCategories = Object.values(categoryMap)
                            .sort((a, b) => b.total - a.total)
                            .slice(0, 5);
                        categoryChartData.labels = sortedCategories.map(c => c.name);
                        categoryChartData.data = sortedCategories.map(c => c.total);
                    }
                }
                
                // If no data, provide sample structure for chart to render
                if (categoryChartData.labels.length === 0) {
                    categoryChartData = { 
                        labels: ["Sample Category 1", "Sample Category 2", "Sample Category 3"], 
                        data: [1000, 800, 600] 
                    };
                }
            } catch (e) {
                console.log("Category chart data not available:", e);
                categoryChartData = { 
                    labels: ["Sample Category 1", "Sample Category 2", "Sample Category 3"], 
                    data: [1000, 800, 600] 
                };
            }
            
            // Chart 2: Monthly Sales Trend (last 12 months)
            let monthlyChartData = { labels: [], data: [] };
            try {
                const last12Months = [];
                const now = new Date();
                for (let i = 11; i >= 0; i--) {
                    const date = new Date(now.getFullYear(), now.getMonth() - i, 1);
                    last12Months.push({
                        month: date.getMonth(),
                        year: date.getFullYear(),
                        label: date.toLocaleDateString('en-US', { month: 'short' })
                    });
                }
                monthlyChartData.labels = last12Months.map(m => m.label);
                
                // Use aggregated monthly data instead of individual orders
                const monthlySales = await this.orm.searchRead(
                    "sale.order",
                    [["state", "in", ["sale", "done"]], ["date_order", ">=", new Date(now.getFullYear(), now.getMonth() - 11, 1).toISOString().split('T')[0]]],
                    ["amount_total", "date_order"],
                    { limit: 100 } // Reduced from 300 - use sampling for large datasets
                );
                
                const monthlyTotals = new Array(12).fill(0);
                for (const order of monthlySales) {
                    const orderDate = new Date(order.date_order);
                    const monthIndex = last12Months.findIndex(m => 
                        m.month === orderDate.getMonth() && m.year === orderDate.getFullYear()
                    );
                    if (monthIndex >= 0) {
                        monthlyTotals[monthIndex] += order.amount_total || 0;
                    }
                }
                monthlyChartData.data = monthlyTotals;
                
                // If all zeros, provide sample data
                if (monthlyChartData.data.every(v => v === 0)) {
                    monthlyChartData.data = [5000, 6000, 5500, 7000, 6500, 8000, 7500, 9000, 8500, 10000, 9500, 11000];
                }
            } catch (e) {
                console.log("Monthly chart data not available:", e);
                const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
                monthlyChartData = { 
                    labels: months, 
                    data: [5000, 6000, 5500, 7000, 6500, 8000, 7500, 9000, 8500, 10000, 9500, 11000] 
                };
            }
            
            // Chart 3: POS Sales by Location
            let posLocationChartData = { labels: [], data: [] };
            try {
                const posOrders = await this.orm.searchRead(
                    "pos.order",
                    [],
                    ["amount_total", "config_id"],
                    { limit: 100 } // Optimized for performance
                );
                const locationMap = {};
                for (const order of posOrders) {
                    const locationId = order.config_id ? order.config_id[0] : "unknown";
                    const locationName = order.config_id ? order.config_id[1] : "Unknown Location";
                    if (!locationMap[locationId]) {
                        locationMap[locationId] = { name: locationName, total: 0 };
                    }
                    locationMap[locationId].total += order.amount_total || 0;
                }
                const sortedLocations = Object.values(locationMap)
                    .sort((a, b) => b.total - a.total)
                    .slice(0, 5);
                posLocationChartData.labels = sortedLocations.map(l => l.name);
                posLocationChartData.data = sortedLocations.map(l => l.total);
                
                // If no data, provide sample
                if (posLocationChartData.labels.length === 0) {
                    posLocationChartData = { 
                        labels: ["Store A", "Store B", "Store C"], 
                        data: [50000, 40000, 30000] 
                    };
                }
            } catch (e) {
                console.log("POS location chart data not available:", e);
                posLocationChartData = { 
                    labels: ["Store A", "Store B", "Store C"], 
                    data: [50000, 40000, 30000] 
                };
            }
            
            // Chart 4: Order Status Distribution
            let orderStatusChartData = { labels: [], data: [] };
            try {
                const allOrders = await this.orm.searchRead(
                    "sale.order",
                    [],
                    ["state"],
                    { limit: 100 } // Optimized for performance
                );
                const statusMap = {};
                for (const order of allOrders) {
                    const state = order.state || "draft";
                    statusMap[state] = (statusMap[state] || 0) + 1;
                }
                orderStatusChartData.labels = Object.keys(statusMap).map(s => s.charAt(0).toUpperCase() + s.slice(1));
                orderStatusChartData.data = Object.values(statusMap);
                
                // If no data, provide sample
                if (orderStatusChartData.labels.length === 0) {
                    orderStatusChartData = { 
                        labels: ["Draft", "Confirmed", "Done"], 
                        data: [10, 25, 15] 
                    };
                }
            } catch (e) {
                console.log("Order status chart data not available:", e);
                orderStatusChartData = { 
                    labels: ["Draft", "Confirmed", "Done"], 
                    data: [10, 25, 15] 
                };
            }
            
            // Create chart widgets with dynamic data
            console.log("📊 [CONTROLLER] Creating chart widgets with data:");
            console.log("  - Category Chart:", categoryChartData);
            console.log("  - Monthly Chart:", monthlyChartData);
            console.log("  - POS Location Chart:", posLocationChartData);
            console.log("  - Order Status Chart:", orderStatusChartData);

            // Additional charts data
            // Chart 5: Top Customers by Revenue
            let topCustomersChartData = { labels: [], data: [] };
            try {
                const customerOrders = await this.orm.searchRead(
                    "sale.order",
                    [["state", "in", ["sale", "done"]]],
                    ["partner_id", "amount_total"],
                    { limit: 50 }
                );
                const customerMap = {};
                for (const order of customerOrders) {
                    if (order.partner_id && order.partner_id.length >= 2) {
                        const customerId = order.partner_id[0];
                        const customerName = order.partner_id[1];
                        if (!customerMap[customerId]) {
                            customerMap[customerId] = { name: customerName, total: 0 };
                        }
                        customerMap[customerId].total += order.amount_total || 0;
                    }
                }
                const topCustomers = Object.values(customerMap)
                    .sort((a, b) => b.total - a.total)
                    .slice(0, 5);
                topCustomersChartData.labels = topCustomers.map(c => c.name.length > 20 ? c.name.substring(0, 20) + '...' : c.name);
                topCustomersChartData.data = topCustomers.map(c => c.total);
                
                if (topCustomersChartData.labels.length === 0) {
                    topCustomersChartData = { labels: ["Customer A", "Customer B", "Customer C"], data: [50000, 40000, 30000] };
                }
            } catch (e) {
                topCustomersChartData = { labels: ["Customer A", "Customer B", "Customer C"], data: [50000, 40000, 30000] };
            }
            
            // Chart 6: Daily Sales (Last 7 Days)
            let dailySalesChartData = { labels: [], data: [] };
            try {
                const now = new Date();
                const last7Days = [];
                for (let i = 6; i >= 0; i--) {
                    const date = new Date(now);
                    date.setDate(date.getDate() - i);
                    last7Days.push({
                        date: date.toISOString().split('T')[0],
                        label: date.toLocaleDateString('en-US', { weekday: 'short', day: 'numeric' })
                    });
                }
                dailySalesChartData.labels = last7Days.map(d => d.label);
                
                const dailyOrders = await this.orm.searchRead(
                    "sale.order",
                    [["state", "in", ["sale", "done"]], ["date_order", ">=", last7Days[0].date]],
                    ["amount_total", "date_order"],
                    { limit: 100 }
                );
                const dailyTotals = new Array(7).fill(0);
                for (const order of dailyOrders) {
                    const orderDate = new Date(order.date_order).toISOString().split('T')[0];
                    const dayIndex = last7Days.findIndex(d => d.date === orderDate);
                    if (dayIndex >= 0) {
                        dailyTotals[dayIndex] += order.amount_total || 0;
                    }
                }
                dailySalesChartData.data = dailyTotals;
                
                if (dailySalesChartData.data.every(v => v === 0)) {
                    dailySalesChartData.data = [5000, 6000, 5500, 7000, 6500, 8000, 7500];
                }
            } catch (e) {
                const labels = [];
                for (let i = 6; i >= 0; i--) {
                    const date = new Date();
                    date.setDate(date.getDate() - i);
                    labels.push(date.toLocaleDateString('en-US', { weekday: 'short', day: 'numeric' }));
                }
                dailySalesChartData = { labels: labels, data: [5000, 6000, 5500, 7000, 6500, 8000, 7500] };
            }
            
            // Chart 7: Product Performance (Top Products by Quantity)
            let productPerformanceChartData = { labels: [], data: [] };
            try {
                const productSales = await this.orm.searchRead(
                    "sale.order.line",
                    [["order_id.state", "in", ["sale", "done"]]],
                    ["product_id", "product_uom_qty"],
                    { limit: 50 }
                );
                const productMap = {};
                for (const line of productSales) {
                    if (line.product_id && line.product_id.length >= 2) {
                        const productId = line.product_id[0];
                        const productName = line.product_id[1];
                        if (!productMap[productId]) {
                            productMap[productId] = { name: productName, qty: 0 };
                        }
                        productMap[productId].qty += line.product_uom_qty || 0;
                    }
                }
                const topProducts = Object.values(productMap)
                    .sort((a, b) => b.qty - a.qty)
                    .slice(0, 6);
                productPerformanceChartData.labels = topProducts.map(p => p.name.length > 15 ? p.name.substring(0, 15) + '...' : p.name);
                productPerformanceChartData.data = topProducts.map(p => p.qty);
                
                if (productPerformanceChartData.labels.length === 0) {
                    productPerformanceChartData = { labels: ["Product A", "Product B", "Product C"], data: [150, 120, 100] };
                }
            } catch (e) {
                productPerformanceChartData = { labels: ["Product A", "Product B", "Product C"], data: [150, 120, 100] };
            }

        this.state.chartWidgets = [
                // Large Charts (Full Width)
                {
                    id: 7,
                    name: "Monthly Sales Trend",
                    widget_type: "chart",
                    chart_type: "line",
                    chart_size: "large", // Large - full width
                    sampleData: {
                        labels: monthlyChartData.labels,
                        datasets: [{
                            label: "Sales",
                            data: monthlyChartData.data,
                            borderColor: 'rgba(54, 162, 235, 0.8)',
                            backgroundColor: 'rgba(54, 162, 235, 0.2)',
                            fill: true,
                            tension: 0.4,
                        }],
                    },
                },
                // Medium Charts (Full width by default for better visibility)
                {
                    id: 6,
                    name: "Sales by Category",
                    widget_type: "chart",
                    chart_type: "pie",
                    chart_size: "medium", // Medium - full width (was half, now full)
                    sampleData: {
                        labels: categoryChartData.labels,
                        datasets: [{
                            label: "Sales",
                            data: categoryChartData.data,
                            backgroundColor: [
                                'rgba(54, 162, 235, 0.8)',
                                'rgba(255, 99, 132, 0.8)',
                                'rgba(75, 192, 192, 0.8)',
                                'rgba(255, 206, 86, 0.8)',
                                'rgba(153, 102, 255, 0.8)',
                            ],
                        }],
                    },
                },
                {
                    id: 8,
                    name: "POS by Location",
                    widget_type: "chart",
                    chart_type: "bar",
                    chart_size: "medium", // Medium - full width
                    sampleData: {
                        labels: posLocationChartData.labels,
                        datasets: [{
                            label: "Sales",
                            data: posLocationChartData.data,
                            backgroundColor: 'rgba(75, 192, 192, 0.8)',
                        }],
                    },
                },
                {
                    id: 9,
                    name: "Order Status",
                    widget_type: "chart",
                    chart_type: "doughnut",
                    chart_size: "medium", // Medium - full width
                    sampleData: {
                        labels: orderStatusChartData.labels,
                        datasets: [{
                            label: "Orders",
                            data: orderStatusChartData.data,
                            backgroundColor: [
                                'rgba(54, 162, 235, 0.8)',
                                'rgba(255, 206, 86, 0.8)',
                                'rgba(75, 192, 192, 0.8)',
                                'rgba(153, 102, 255, 0.8)',
                                'rgba(255, 99, 132, 0.8)',
                            ],
                        }],
                    },
                },
                // Small Charts (Full width for better visibility)
                {
                    id: 10,
                    name: "Top Customers",
                    widget_type: "chart",
                    chart_type: "horizontal_bar",
                    chart_size: "small", // Small - full width (was 1/3, now full)
                    sampleData: {
                        labels: topCustomersChartData.labels,
                        datasets: [{
                            label: "Revenue",
                            data: topCustomersChartData.data,
                            backgroundColor: 'rgba(153, 102, 255, 0.8)',
                        }],
                    },
                },
                {
                    id: 11,
                    name: "Daily Sales (7d)",
                    widget_type: "chart",
                    chart_type: "bar",
                    chart_size: "small", // Small - full width
                    sampleData: {
                        labels: dailySalesChartData.labels,
                        datasets: [{
                            label: "Sales",
                            data: dailySalesChartData.data,
                            backgroundColor: 'rgba(255, 206, 86, 0.8)',
                        }],
                    },
                },
                {
                    id: 12,
                    name: "Product Performance",
                    widget_type: "chart",
                    chart_type: "bar",
                    chart_size: "small", // Small - full width
                    sampleData: {
                        labels: productPerformanceChartData.labels,
                        datasets: [{
                            label: "Quantity",
                            data: productPerformanceChartData.data,
                            backgroundColor: 'rgba(255, 99, 132, 0.8)',
                        }],
                    },
                },
                {
                    id: 13,
                    name: "Revenue Overview",
                    widget_type: "chart",
                    chart_type: "area",
                    chart_size: "medium",
                    sampleData: {
                        labels: monthlyChartData.labels.slice(0, 6), // Last 6 months
                        datasets: [{
                            label: "Revenue",
                            data: monthlyChartData.data.slice(0, 6),
                            borderColor: 'rgba(75, 192, 192, 0.8)',
                            backgroundColor: 'rgba(75, 192, 192, 0.3)',
                            fill: true,
                            tension: 0.4,
                        }],
                    },
                },
            ];
            
            console.log("✅ [CONTROLLER] Chart widgets created:", this.state.chartWidgets.length);
            
            // ========== FETCH DYNAMIC TABLE DATA ==========
            console.log("📊 Fetching dynamic table data...");
            
            // Table 1: Top Products (by revenue from sale orders)
            let topProductsData = [];
            try {
                // Get top products by revenue from sale order lines (sampled)
                const orderLines = await this.orm.searchRead(
                    "sale.order.line",
                    [["order_id.state", "in", ["sale", "done"]]],
                    ["product_id", "product_uom_qty", "price_subtotal"],
                    { limit: 50 } // Reduced from 100 for better performance
                );
                const productMap = {};
                for (const line of orderLines) {
                    if (line.product_id && line.product_id.length >= 2) {
                        const productId = line.product_id[0];
                        const productName = line.product_id[1];
                        if (!productMap[productId]) {
                            productMap[productId] = {
                                name: productName,
                                sales: 0,
                                revenue: 0
                            };
                        }
                        productMap[productId].sales += line.product_uom_qty || 0;
                        productMap[productId].revenue += line.price_subtotal || 0;
                    }
                }
                // Get category for each product
                const productIds = Object.keys(productMap).map(id => parseInt(id));
                if (productIds.length > 0) {
                    const products = await this.orm.searchRead(
                        "product.product",
                        [["id", "in", productIds]],
                        ["id", "categ_id"],
                        { limit: 50 } // Reduced from 100
                    );
                    const categoryMap = {};
                    for (const p of products) {
                        categoryMap[p.id] = p.categ_id ? p.categ_id[1] : "Uncategorized";
                    }
                    topProductsData = Object.entries(productMap)
                        .map(([productId, p]) => ({
                            product: p.name,
                            category: categoryMap[parseInt(productId)] || "Uncategorized",
                            sales: Math.round(p.sales),
                            revenue: p.revenue
                        }))
                        .sort((a, b) => b.revenue - a.revenue)
                        .slice(0, 5);
                }
            } catch (e) {
                console.log("Top products data not available:", e);
                topProductsData = [];
            }
            
            // Table 2: Recent Orders
            let recentOrdersData = [];
            try {
                const recentOrders = await this.orm.searchRead(
                    "sale.order",
                    [],
                    ["name", "partner_id", "date_order", "amount_total", "state"],
                    { limit: 10, order: "date_order desc" }
                );
                recentOrdersData = recentOrders.map(o => ({
                    order: o.name || "N/A",
                    customer: o.partner_id ? o.partner_id[1] : "Unknown",
                    date: o.date_order ? o.date_order.split(' ')[0] : "N/A",
                    amount: o.amount_total || 0,
                    status: o.state ? o.state.charAt(0).toUpperCase() + o.state.slice(1) : "Draft"
                }));
            } catch (e) {
                console.log("Recent orders data not available:", e);
                recentOrdersData = [];
            }
            
            // Table 3: POS Transactions
            let posTransactionsData = [];
            try {
                const posTransactions = await this.orm.searchRead(
                    "pos.order",
                    [],
                    ["name", "config_id", "user_id", "amount_total", "date_order"],
                    { limit: 10, order: "date_order desc" }
                );
                posTransactionsData = posTransactions.map(t => {
                    const date = new Date(t.date_order);
                    return {
                        transaction: t.name || "N/A",
                        location: t.config_id ? t.config_id[1] : "Unknown",
                        cashier: t.user_id ? t.user_id[1] : "Unknown",
                        amount: t.amount_total || 0,
                        time: date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: true })
                    };
                });
            } catch (e) {
                console.log("POS transactions data not available:", e);
                posTransactionsData = [];
            }
            
            // Create table widgets with dynamic data
        this.state.tableWidgets = [
            {
                    id: 10,
                    name: "Top Products",
                    widget_type: "table",
                    sampleData: topProductsData.length > 0 ? topProductsData : [],
                },
                {
                    id: 11,
                    name: "Recent Orders",
                    widget_type: "table",
                    sampleData: recentOrdersData.length > 0 ? recentOrdersData : [],
                },
                {
                    id: 12,
                    name: "POS Transactions",
                widget_type: "table",
                    sampleData: posTransactionsData.length > 0 ? posTransactionsData : [],
                },
            ];
            
            console.log("✅ All dynamic data loaded successfully");
            
            // Update state using requestAnimationFrame for smooth DOM updates
            if (window.requestAnimationFrame) {
                requestAnimationFrame(() => {
                    // State updates will trigger re-render
                });
            }
        } catch (error) {
            console.error("❌ Error loading chart/table data:", error);
        }
    }

    async refreshDashboard() {
        await this.loadDashboard();
    }

    getKPIWidgetComponent(widget) {
        const layoutMap = {
            'layout_1': 'ult_dashboard.KPILayout1',
            'layout_2': 'ult_dashboard.KPILayout2',
            'layout_3': 'ult_dashboard.KPILayout3',
            'layout_4': 'ult_dashboard.KPILayout4',
            'layout_5': 'ult_dashboard.KPILayout5',
            'layout_6': 'ult_dashboard.KPILayout6',
            'layout_7': 'ult_dashboard.KPILayout7',
        };
        return layoutMap[widget.kpi_layout] || 'ult_dashboard.KPILayout1';
    }

    get DashboardUtils() {
        return DashboardUtils;
    }

    /**
     * Handle date range change (debounced to avoid rapid reloads)
     */
    onDateRangeChange(dateRange) {
        // Debounce to avoid rapid reloads
        if (this._dateRangeChangeDebounce) {
            clearTimeout(this._dateRangeChangeDebounce);
        }
        
        this._dateRangeChangeDebounce = setTimeout(() => {
            console.log("📅 Date range changed:", dateRange);
            this.state.dateRange = dateRange;
            // Reload all widgets with new date range
            this.reloadAllWidgets(dateRange);
        }, 500); // 500ms debounce
    }

    /**
     * Reload all widgets with date range
     */
    async reloadAllWidgets(dateRange) {
        try {
            console.log("🔄 Reloading widgets with date range:", dateRange);
            
            // Reload sample widgets with date range (this will update KPI widgets)
            // Note: createSampleWidgets already updates state.kpiWidgets, so no need to force re-render
            await this.createSampleWidgets(dateRange);
            
            console.log("✅ Widgets reloaded with date range:", dateRange);
        } catch (error) {
            console.error("Error reloading widgets:", error);
        }
    }

    /**
     * Get date range for API calls
     */
    getDateRangeParams() {
        if (this.state.dateRange && this.state.dateRange.startDate && this.state.dateRange.endDate) {
            return {
                start_date: this.state.dateRange.startDate,
                end_date: this.state.dateRange.endDate,
            };
        }
        return {};
    }

    /**
     * Export dashboard data
     */
    exportDashboard(format = 'csv') {
        const allData = [];
        
        // Collect all table widget data
        this.state.tableWidgets.forEach(widget => {
            if (widget.table_data && widget.table_data.length > 0) {
                allData.push(...widget.table_data);
            }
        });

        if (allData.length > 0) {
            const filename = `dashboard_export_${new Date().toISOString().split('T')[0]}`;
            if (format === 'csv') {
                ExportUtils.exportToCSV(allData, `${filename}.csv`);
            } else if (format === 'excel') {
                ExportUtils.exportToExcel(allData, `${filename}.xlsx`);
            }
        } else {
            console.warn('No data to export');
        }
    }

    /**
     * Export widget data
     */
    exportWidget(widget, format = 'csv') {
        ExportUtils.exportWidgetData(widget, format);
    }

    switchView(view) {
        this.state.currentView = view;
        
        // Open settings panel if switching to settings view
        if (view === 'settings') {
            this.state.settingsPanelOpen = true;
        } else {
            this.state.settingsPanelOpen = false;
        }
        
        // When switching back to dashboard, apply saved chart sizes
        if (view === 'dashboard') {
            // Wait for DOM to update, then apply chart sizes
            setTimeout(() => {
                this.applyChartSizes();
                // Also re-initialize drag and drop to ensure resize controls are added
                if (this.chartsGridRef && this.chartsGridRef.el) {
                    this.setupDragAndDropForGrid(this.chartsGridRef.el, 'chart');
                }
            }, 300);
        }
    }

    /**
     * Load saved widget preferences from localStorage
     */
    loadWidgetPreferences() {
        try {
            const savedOrder = localStorage.getItem('ult_dashboard_widget_order');
            const savedHidden = localStorage.getItem('ult_dashboard_hidden_widgets');
            const savedChartSizes = localStorage.getItem('ult_dashboard_chart_sizes');
            
            if (savedOrder) {
                this.state.widgetOrder = JSON.parse(savedOrder);
            }
            
            if (savedHidden) {
                this.state.hiddenWidgets = new Set(JSON.parse(savedHidden));
            }
            
            if (savedChartSizes) {
                this.state.chartSizes = JSON.parse(savedChartSizes);
            }
            
            const savedHiddenValues = localStorage.getItem('ult_dashboard_hidden_values');
            if (savedHiddenValues) {
                this.state.hiddenValues = new Set(JSON.parse(savedHiddenValues));
            }
            
            const savedTheme = localStorage.getItem('ult_dashboard_theme');
            if (savedTheme) {
                this.state.theme = savedTheme;
            }
            
            // Load edit mode preference
            const savedEditMode = localStorage.getItem('ult_dashboard_edit_mode');
            if (savedEditMode === 'true') {
                this.state.editMode = true;
            }
        } catch (error) {
            console.error("Error loading widget preferences:", error);
        }
    }

    /**
     * Save widget preferences to localStorage
     */
    saveWidgetPreferences() {
        try {
            localStorage.setItem('ult_dashboard_widget_order', JSON.stringify(this.state.widgetOrder));
            localStorage.setItem('ult_dashboard_hidden_widgets', JSON.stringify(Array.from(this.state.hiddenWidgets)));
            localStorage.setItem('ult_dashboard_chart_sizes', JSON.stringify(this.state.chartSizes));
            localStorage.setItem('ult_dashboard_hidden_values', JSON.stringify(Array.from(this.state.hiddenValues)));
            localStorage.setItem('ult_dashboard_theme', this.state.theme);
            localStorage.setItem('ult_dashboard_edit_mode', String(this.state.editMode));
        } catch (error) {
            console.error("Error saving widget preferences:", error);
        }
    }

    /**
     * Load dashboard settings from localStorage
     */
    loadDashboardSettings() {
        try {
            const saved = localStorage.getItem('ult_dashboard_settings');
            if (saved) {
                const settings = JSON.parse(saved);
                this.state.dashboardSettings = { ...this.state.dashboardSettings, ...settings };
                // Update dashboard name in header if changed
                if (settings.name) {
                    const headerTitle = document.querySelector('.ult_dashboard_header h1');
                    if (headerTitle) {
                        headerTitle.textContent = settings.name;
                    }
                }
            }
        } catch (error) {
            console.error("Error loading dashboard settings:", error);
        }
    }

    /**
     * Save dashboard settings to localStorage and backend
     */
    async saveDashboardSettings() {
        try {
            // Save to localStorage
            localStorage.setItem('ult_dashboard_settings', JSON.stringify(this.state.dashboardSettings));
            
            // Save to backend if dashboard has an ID
            try {
                await this.rpc("/dashboard/update_dashboard_settings", {
                    settings: this.state.dashboardSettings,
                });
                console.log("✅ Dashboard settings saved to backend");
            } catch (error) {
                console.warn("⚠️ Could not save settings to backend:", error);
            }
            
            // Update dashboard name in header
            const headerTitle = document.querySelector('.ult_dashboard_header h1');
            if (headerTitle) {
                headerTitle.textContent = this.state.dashboardSettings.name;
            }
            
            // Apply settings
            this.applyDashboardSettings();
            
            // Close settings panel and return to dashboard
            this.state.settingsPanelOpen = false;
            if (this.state.currentView === 'settings') {
                this.switchView('dashboard');
            }
        } catch (error) {
            console.error("Error saving dashboard settings:", error);
        }
    }

    /**
     * Apply dashboard settings
     */
    applyDashboardSettings() {
        // Apply auto-refresh if enabled
        if (this.state.dashboardSettings.autoRefresh) {
            // Auto-refresh logic can be implemented here
            console.log(`Auto-refresh enabled: ${this.state.dashboardSettings.refreshInterval}s`);
        }
        
        // Apply default date range if not already set
        if (!this.state.dateRange.startDate && this.state.dashboardSettings.defaultDateRange) {
            // This will be handled by DateRangeFilter component
        }
    }

    /**
     * Toggle settings panel (deprecated - use switchView('settings') instead)
     */
    toggleSettingsPanel() {
        if (this.state.currentView === 'settings') {
            this.switchView('dashboard');
        } else {
            this.switchView('settings');
        }
    }

    /**
     * Handle settings input change
     */
    onSettingChange(setting, value) {
        if (setting === 'autoRefresh' || setting === 'showNotifications' || setting === 'compactMode') {
            this.state.dashboardSettings[setting] = value === true || value === 'true';
        } else if (setting === 'refreshInterval' || setting === 'maxDataLimit') {
            this.state.dashboardSettings[setting] = parseInt(value) || 0;
        } else {
            this.state.dashboardSettings[setting] = value;
        }
    }

    /**
     * Resize chart widget (full, half, third)
     */
    resizeChart(widgetId, size) {
        // size: 'full' (12 columns), 'half' (6 columns), 'third' (4 columns)
        this.state.chartSizes[widgetId] = size;
        this.saveWidgetPreferences();
        
        // Update DOM element
        setTimeout(() => {
            const widgetElement = document.querySelector(`[data-widget-id="${widgetId}"][data-widget-type="chart"]`);
            if (widgetElement) {
                widgetElement.setAttribute('data-chart-size', size);
                // Remove old size classes
                widgetElement.classList.remove('ult_chart_size_large', 'ult_chart_size_wide', 'ult_chart_size_medium', 'ult_chart_size_small');
                console.log(`✅ Chart ${widgetId} resized to ${size}`);
            }
        }, 50);
    }
    
    /**
     * Apply saved chart sizes to DOM
     */
    applyChartSizes() {
        if (!this.chartsGridRef || !this.chartsGridRef.el) return;
        
        const charts = this.chartsGridRef.el.querySelectorAll('.ult_draggable_widget[data-widget-type="chart"]');
        charts.forEach(widget => {
            const widgetId = widget.getAttribute('data-widget-id');
            if (!widgetId) return;
            
            // Get saved size or default
            const savedSize = this.state.chartSizes[widgetId];
            const widgetData = this.state.chartWidgets.find(w => w.id === parseInt(widgetId));
            const defaultSize = widgetData?.chart_size || 'half';
            const sizeToApply = savedSize || defaultSize;
            
            // Update data attribute
            widget.setAttribute('data-chart-size', sizeToApply);
            
            // Update CSS classes - remove all size classes first
            widget.classList.remove('ult_chart_size_large', 'ult_chart_size_wide', 'ult_chart_size_medium', 'ult_chart_size_small', 'ult_chart_size_full', 'ult_chart_size_half', 'ult_chart_size_third');
            
            // Add the correct size class
            widget.classList.add(`ult_chart_size_${sizeToApply}`);
            
            // Save to state if not already saved
            if (!savedSize) {
                this.state.chartSizes[widgetId] = sizeToApply;
            }
        });
        
        // Save preferences after applying
        this.saveWidgetPreferences();
    }

    /**
     * Initialize drag-and-drop functionality for all widgets
     */
    initializeDragAndDrop() {
        // Use setTimeout to ensure DOM is ready
        setTimeout(() => {
            // Initialize drag-and-drop for all widget grids
            this.setupDragAndDropForGrid(this.kpiGridRef.el, 'kpi');
            this.setupDragAndDropForGrid(this.chartsGridRef.el, 'chart');
            this.setupDragAndDropForGrid(this.tablesGridRef.el, 'table');
        }, 500);
    }
    
    /**
     * Setup drag-and-drop for a specific grid with resize capability for charts
     */
    setupDragAndDropForGrid(gridElement, widgetType) {
        if (!gridElement) return;
        
        const widgets = gridElement.querySelectorAll('.ult_draggable_widget');
        let draggedElement = null;
        let dragOverElement = null;
        let resizeZone = null; // Track resize zone for charts
        
        widgets.forEach((widget) => {
            const widgetId = widget.getAttribute('data-widget-id');
            if (!widgetId) return;
            
            // Apply saved chart size if exists
            if (widgetType === 'chart' && this.state.chartSizes[widgetId]) {
                widget.setAttribute('data-chart-size', this.state.chartSizes[widgetId]);
            }
            
            // Add resize buttons for charts
            if (widgetType === 'chart') {
                this.addResizeControls(widget, widgetId);
            }
            
            // Drag start
            widget.addEventListener('dragstart', (e) => {
                // Don't drag if clicking resize button
                if (e.target.closest('.ult_chart_resize_btn')) {
                    e.preventDefault();
                    return;
                }
                
                draggedElement = widget;
                e.dataTransfer.effectAllowed = 'move';
                e.dataTransfer.setData('text/plain', widgetId);
                e.dataTransfer.setData('widget-type', widgetType);
                widget.classList.add('ult_widget_dragging');
                
                // Add ghost image
                const dragHandle = widget.querySelector('.ult_widget_drag_handle');
                if (dragHandle && e.dataTransfer.setDragImage) {
                    const dragImage = widget.cloneNode(true);
                    dragImage.style.width = widget.offsetWidth + 'px';
                    dragImage.style.opacity = '0.8';
                    document.body.appendChild(dragImage);
                    dragImage.style.position = 'absolute';
                    dragImage.style.top = '-1000px';
                    e.dataTransfer.setDragImage(dragImage, 0, 0);
                    setTimeout(() => document.body.removeChild(dragImage), 0);
                }
            });
            
            // Drag end
            widget.addEventListener('dragend', (e) => {
                widget.classList.remove('ult_widget_dragging');
                if (dragOverElement) {
                    dragOverElement.classList.remove('ult_widget_drag_over');
                }
                // Remove resize zone indicators
                gridElement.querySelectorAll('.ult_resize_zone_indicator').forEach(el => el.remove());
                draggedElement = null;
                dragOverElement = null;
                resizeZone = null;
                
                // Update widget order after drop
                this.updateWidgetOrderForGrid(gridElement, widgetType);
            });
            
            // Drag over - visual feedback and resize detection for charts
            widget.addEventListener('dragover', (e) => {
                e.preventDefault();
                e.dataTransfer.dropEffect = 'move';
                
                if (draggedElement && draggedElement !== widget && widgetType === 'chart') {
                    // Detect resize zones for charts (left/right edges)
                    const rect = widget.getBoundingClientRect();
                    const x = e.clientX;
                    const edgeThreshold = 50; // pixels from edge
                    
                    // Left edge - expand to full width
                    if (x - rect.left < edgeThreshold) {
                        resizeZone = 'full';
                        this.showResizeZoneIndicator(widget, 'full', 'left');
                        e.dataTransfer.dropEffect = 'copy';
                    }
                    // Right edge - shrink to third
                    else if (rect.right - x < edgeThreshold) {
                        resizeZone = 'third';
                        this.showResizeZoneIndicator(widget, 'third', 'right');
                        e.dataTransfer.dropEffect = 'copy';
                    }
                    // Center - normal half size
                    else {
                        resizeZone = 'half';
                        this.showResizeZoneIndicator(widget, 'half', 'center');
                        e.dataTransfer.dropEffect = 'move';
                    }
                }
                
                if (draggedElement && draggedElement !== widget) {
                    const afterElement = this.getDragAfterElement(gridElement, e.clientY);
                    
                    // Remove previous drag-over class
                    if (dragOverElement && dragOverElement !== widget) {
                        dragOverElement.classList.remove('ult_widget_drag_over');
                    }
                    
                    // Add drag-over class to current element
                    if (dragOverElement !== widget) {
                        widget.classList.add('ult_widget_drag_over');
                        dragOverElement = widget;
                    }
                    
                    // Move element visually (only if not resizing)
                    if (widgetType !== 'chart' || resizeZone === 'half') {
                        if (afterElement == null) {
                            if (draggedElement.nextSibling !== null) {
                                gridElement.appendChild(draggedElement);
                            }
                        } else if (draggedElement !== afterElement) {
                            gridElement.insertBefore(draggedElement, afterElement);
                        }
                    }
                }
            });
            
            // Drag leave
            widget.addEventListener('dragleave', (e) => {
                // Only remove class if we're leaving the widget area
                if (!widget.contains(e.relatedTarget)) {
                    widget.classList.remove('ult_widget_drag_over');
                    // Remove resize zone indicators
                    widget.querySelectorAll('.ult_resize_zone_indicator').forEach(el => el.remove());
                    resizeZone = null;
                }
            });
            
            // Drop
            widget.addEventListener('drop', (e) => {
                e.preventDefault();
                e.stopPropagation();
                widget.classList.remove('ult_widget_drag_over');
                
                // Handle resize for charts
                if (widgetType === 'chart' && resizeZone && draggedElement) {
                    const draggedId = draggedElement.getAttribute('data-widget-id');
                    if (draggedId) {
                        this.resizeChart(draggedId, resizeZone);
                    }
                }
                
                // Remove resize zone indicators
                gridElement.querySelectorAll('.ult_resize_zone_indicator').forEach(el => el.remove());
                resizeZone = null;
                
                this.updateWidgetOrderForGrid(gridElement, widgetType);
            });
        });
        
        // Also handle drop on grid container itself
        gridElement.addEventListener('dragover', (e) => {
            e.preventDefault();
            e.dataTransfer.dropEffect = 'move';
        });
        
        gridElement.addEventListener('drop', (e) => {
            e.preventDefault();
            e.stopPropagation();
            if (draggedElement && !gridElement.contains(draggedElement)) {
                // Widget from another grid - move it
                gridElement.appendChild(draggedElement);
                this.updateWidgetOrderForGrid(gridElement, widgetType);
            }
        });
    }
    
    /**
     * Add resize controls to chart widget
     */
    addResizeControls(widget, widgetId) {
        // Check if controls already exist
        if (widget.querySelector('.ult_chart_resize_controls')) return;
        
        const controls = document.createElement('div');
        controls.className = 'ult_chart_resize_controls';
        controls.innerHTML = `
            <button class="ult_chart_resize_btn" title="Full Width (1 per row)" data-size="full">
                <i class="fa fa-arrows-alt"></i>
            </button>
            <button class="ult_chart_resize_btn" title="Half Width (2 per row)" data-size="half">
                <i class="fa fa-columns"></i>
            </button>
            <button class="ult_chart_resize_btn" title="Third Width (3 per row)" data-size="third">
                <i class="fa fa-th"></i>
            </button>
        `;
        
        // Add click handlers
        controls.querySelectorAll('.ult_chart_resize_btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const size = btn.getAttribute('data-size');
                this.resizeChart(widgetId, size);
            });
        });
        
        // Insert after drag handle
        const dragHandle = widget.querySelector('.ult_widget_drag_handle');
        if (dragHandle) {
            dragHandle.parentNode.insertBefore(controls, dragHandle.nextSibling);
        } else {
            widget.insertBefore(controls, widget.firstChild);
        }
    }
    
    /**
     * Show resize zone indicator
     */
    showResizeZoneIndicator(widget, size, position) {
        // Remove existing indicators
        widget.querySelectorAll('.ult_resize_zone_indicator').forEach(el => el.remove());
        
        const indicator = document.createElement('div');
        indicator.className = `ult_resize_zone_indicator ult_resize_zone_${size} ult_resize_zone_${position}`;
        indicator.textContent = size === 'full' ? '1 per row' : size === 'half' ? '2 per row' : '3 per row';
        widget.appendChild(indicator);
    }

    /**
     * Get the element after which to insert the dragged element
     */
    getDragAfterElement(container, y) {
        const draggableElements = [...container.querySelectorAll('.ult_draggable_widget:not(.ult_widget_dragging)')];
        
        return draggableElements.reduce((closest, child) => {
            const box = child.getBoundingClientRect();
            const offset = y - box.top - box.height / 2;
            
            if (offset < 0 && offset > closest.offset) {
                return { offset: offset, element: child };
            } else {
                return closest;
            }
        }, { offset: Number.NEGATIVE_INFINITY }).element;
    }
    
    /**
     * Update widget order for a specific grid
     */
    updateWidgetOrderForGrid(gridElement, widgetType) {
        if (!gridElement) return;
        
        const widgets = gridElement.querySelectorAll('.ult_draggable_widget');
        const newOrder = Array.from(widgets).map(w => w.getAttribute('data-widget-id')).filter(id => id);
        
        // Update state based on widget type
        if (widgetType === 'kpi') {
            const orderedWidgets = [];
            newOrder.forEach(id => {
                const widget = this.state.kpiWidgets.find(w => w.id == id);
                if (widget) orderedWidgets.push(widget);
            });
            // Add any widgets not in new order
            this.state.kpiWidgets.forEach(w => {
                if (!orderedWidgets.find(ow => ow.id === w.id)) {
                    orderedWidgets.push(w);
                }
            });
            this.state.kpiWidgets = orderedWidgets;
        } else if (widgetType === 'chart') {
            const orderedWidgets = [];
            newOrder.forEach(id => {
                const widget = this.state.chartWidgets.find(w => w.id == id);
                if (widget) orderedWidgets.push(widget);
            });
            this.state.chartWidgets.forEach(w => {
                if (!orderedWidgets.find(ow => ow.id === w.id)) {
                    orderedWidgets.push(w);
                }
            });
            this.state.chartWidgets = orderedWidgets;
        } else if (widgetType === 'table') {
            const orderedWidgets = [];
            newOrder.forEach(id => {
                const widget = this.state.tableWidgets.find(w => w.id == id);
                if (widget) orderedWidgets.push(widget);
            });
            this.state.tableWidgets.forEach(w => {
                if (!orderedWidgets.find(ow => ow.id === w.id)) {
                    orderedWidgets.push(w);
                }
            });
            this.state.tableWidgets = orderedWidgets;
        }
        
        // Save preferences
        this.saveWidgetPreferences();
    }

    /**
     * Update widget order after drag-and-drop (deprecated - use updateWidgetOrderForGrid)
     */
    updateWidgetOrder() {
        // This method is kept for backward compatibility
        this.updateWidgetOrderForGrid(this.kpiGridRef.el, 'kpi');
    }

    /**
     * Toggle widget visibility
     */
    toggleWidgetVisibility(widgetId) {
        if (this.state.hiddenWidgets.has(widgetId)) {
            this.state.hiddenWidgets.delete(widgetId);
        } else {
            this.state.hiddenWidgets.add(widgetId);
        }
        this.saveWidgetPreferences();
    }

    /**
     * Check if widget is hidden
     */
    isWidgetHidden(widgetId) {
        return this.state.hiddenWidgets.has(widgetId);
    }

    /**
     * Toggle show/hide data values for a widget
     */
    toggleWidgetValues(widgetId) {
        if (this.state.hiddenValues.has(widgetId)) {
            this.state.hiddenValues.delete(widgetId);
        } else {
            this.state.hiddenValues.add(widgetId);
        }
        this.saveWidgetPreferences();
    }

    /**
     * Edit KPI target value
     */
    async editKpiTarget(widget) {
        const currentTarget = widget.kpi_target || 0;
        const targetValue = prompt(`Set target for ${widget.name}:`, currentTarget);
        
        if (targetValue !== null) {
            const numValue = parseFloat(targetValue);
            if (!isNaN(numValue)) {
                widget.kpi_target = numValue;
                // Save to backend if widget has an ID
                if (widget.id) {
                    try {
                        await this.rpc("/dashboard/update_widget_target", {
                            widget_id: widget.id,
                            target: numValue,
                        });
                        console.log(`✅ Target updated for widget ${widget.id}: ${numValue}`);
                    } catch (error) {
                        console.error("Error updating target:", error);
                    }
                }
            }
        }
    }

    /**
     * Toggle instant edit mode
     */
    toggleEditMode() {
        console.log('✅ toggleEditMode called. Current state:', this.state.editMode);
        const newEditMode = !this.state.editMode;
        this.state.editMode = newEditMode;
        console.log('✅ Edit mode toggled to:', this.state.editMode ? 'ON' : 'OFF');
        if (!this.state.editMode) {
            this.state.editingWidgetId = null;
        }
        this.saveWidgetPreferences();
    }

    /**
     * Start editing widget name (instant edit mode)
     */
    startEditingWidget(widget) {
        if (!this.state.editMode) {
            console.log('❌ startEditingWidget: Edit mode is OFF');
            return;
        }
        console.log('✅ startEditingWidget: Setting editingWidgetId to', widget.id);
        this.state.editingWidgetId = widget.id;
        
        // Focus input after render - use requestAnimationFrame to ensure DOM is updated
        requestAnimationFrame(() => {
            setTimeout(() => {
                const input = document.querySelector(`[data-widget-id="${widget.id}"] .ult_widget_edit_input`);
                console.log('✅ Looking for input:', `[data-widget-id="${widget.id}"] .ult_widget_edit_input`);
                if (input) {
                    console.log('✅ Input found, focusing...');
                    input.focus();
                    input.select();
                } else {
                    console.log('❌ Input not found! Trying alternative selector...');
                    // Try alternative selector
                    const alternativeInput = document.querySelector(`input.ult_widget_edit_input[data-widget-id="${widget.id}"]`) ||
                                           document.querySelector(`.ult_widget_edit_input`);
                    if (alternativeInput) {
                        console.log('✅ Alternative input found!');
                        alternativeInput.focus();
                        alternativeInput.select();
                    }
                }
            }, 150);
        });
    }

    /**
     * Handle click on widget title to start editing (if edit mode is enabled)
     */
    handleWidgetTitleClick(widget) {
        console.log('✅ handleWidgetTitleClick called. Edit mode:', this.state.editMode, 'Widget:', widget.name);
        if (this.state.editMode) {
            console.log('✅ Starting edit for widget:', widget.name);
            this.startEditingWidget(widget);
        } else {
            console.log('❌ Edit mode is OFF. Cannot edit widget.');
        }
    }

    /**
     * Handle keydown event for widget name editing
     */
    handleWidgetNameKeydown(ev, widget) {
        if (ev.key === 'Enter') {
            this.saveWidgetName(widget, ev.target.value);
        } else if (ev.key === 'Escape') {
            this.cancelEditingWidget();
        }
    }

    /**
     * Save widget name (instant edit mode)
     */
    async saveWidgetName(widget, newName) {
        if (!newName || newName.trim() === '') {
            this.state.editingWidgetId = null;
            return;
        }
        
        widget.name = newName.trim();
        this.state.editingWidgetId = null;
        
        // Save to backend if widget has an ID
        if (widget.id) {
            try {
                await this.rpc("/dashboard/update_widget_name", {
                    widget_id: widget.id,
                    name: widget.name,
                });
                console.log(`✅ Widget name updated: ${widget.name}`);
            } catch (error) {
                console.error("Error updating widget name:", error);
            }
        }
    }

    /**
     * Cancel editing widget
     */
    cancelEditingWidget() {
        this.state.editingWidgetId = null;
    }

    /**
     * Set theme
     */
    setTheme(theme) {
        this.state.theme = theme;
        localStorage.setItem('ult_dashboard_theme', theme);
        // Apply theme CSS class to body
        document.body.className = document.body.className.replace(/ult_theme_\w+/g, '');
        document.body.classList.add(`ult_theme_${theme}`);
        this.saveWidgetPreferences();
    }

    /**
     * Load theme from localStorage
     */
    loadTheme() {
        const savedTheme = localStorage.getItem('ult_dashboard_theme');
        if (savedTheme) {
            this.state.theme = savedTheme;
            document.body.classList.add(`ult_theme_${savedTheme}`);
        }
    }

    toggleQuickAccessMenu() {
        this.state.quickAccessMenuOpen = !this.state.quickAccessMenuOpen;
    }

    handleClickOutside(event) {
        if (this.quickAccessRef.el && !this.quickAccessRef.el.contains(event.target)) {
            this.state.quickAccessMenuOpen = false;
        }
    }

    async openQuickAccess(menuType) {
        try {
            this.state.quickAccessMenuOpen = false; // Close menu after selection
            
            let action = null;
            switch(menuType) {
                case 'pos':
                    action = {
                        type: 'ir.actions.act_window',
                        name: 'Point of Sale',
                        res_model: 'pos.session',
                        views: [[false, 'tree'], [false, 'form']],
                        target: 'current',
                    };
                    break;
                case 'sales':
                    action = {
                        type: 'ir.actions.act_window',
                        name: 'Sales',
                        res_model: 'sale.order',
                        views: [[false, 'tree'], [false, 'form']],
                        target: 'current',
                    };
                    break;
                case 'products':
                    action = {
                        type: 'ir.actions.act_window',
                        name: 'Products',
                        res_model: 'product.template',
                        views: [[false, 'tree'], [false, 'form']],
                        target: 'current',
                    };
                    break;
                case 'pricelist':
                    action = {
                        type: 'ir.actions.act_window',
                        name: 'Pricelists',
                        res_model: 'product.pricelist',
                        views: [[false, 'tree'], [false, 'form']],
                        target: 'current',
                    };
                    break;
                case 'inventory':
                    action = {
                        type: 'ir.actions.act_window',
                        name: 'Inventory',
                        res_model: 'stock.quant',
                        views: [[false, 'tree'], [false, 'form']],
                        target: 'current',
                    };
                    break;
                case 'settings':
                    action = {
                        type: 'ir.actions.act_window',
                        name: 'Settings',
                        res_model: 'res.config.settings',
                        views: [[false, 'form']],
                        target: 'new',
                    };
                    break;
            }
            
            if (action) {
                await this.action.doAction(action);
            }
        } catch (error) {
            console.error("Error opening quick access:", error);
        }
    }
}

// Define template inline to ensure it's always available
DashboardController.template = xml`
    <div class="ult_dashboard_container">
        <div class="ult_dashboard_header">
                <div class="ult_dashboard_header_top_row">
                    <h1 t-esc="state.dashboardSettings.name || 'Ultimate Dashboard'">Ultimate Dashboard</h1>
                <!-- Global Search Bar - Centered -->
                <div class="ult_global_search_wrapper">
                    <GlobalSearchBar/>
                </div>
                <div class="ult_dashboard_header_actions">
                    <!-- Theme Selector -->
                    <div class="ult_theme_selector_navbar">
                        <select class="ult_theme_select_navbar" t-att-value="state.theme" t-on-change="(ev) => this.setTheme(ev.target.value)" title="Select Theme">
                            <option value="light">Light</option>
                            <option value="dark">Dark</option>
                            <option value="blue">Blue</option>
                            <option value="purple">Purple</option>
                        </select>
                    </div>
                    <!-- Notifications Center -->
                    <NotificationsCenter/>
            <!-- Quick Access Menu -->
            <div class="ult_quick_access_container" t-ref="quick_access">
                <button class="ult_quick_access_toggle" 
                        t-on-click="toggleQuickAccessMenu"
                        t-att-class="state.quickAccessMenuOpen ? 'ult_quick_access_toggle active' : 'ult_quick_access_toggle'">
                    <i class="fa fa-bolt"></i> Quick Access
                    <i class="fa fa-chevron-down" t-att-class="state.quickAccessMenuOpen ? 'fa-chevron-up' : 'fa-chevron-down'"></i>
                </button>
                <div class="ult_quick_access_dropdown" t-if="state.quickAccessMenuOpen">
                    <button class="ult_quick_access_item" t-on-click="() => this.openQuickAccess('pos')">
                        <i class="fa fa-shopping-cart"></i> POS
                    </button>
                    <button class="ult_quick_access_item" t-on-click="() => this.openQuickAccess('sales')">
                        <i class="fa fa-file-invoice-dollar"></i> Sales
                    </button>
                    <button class="ult_quick_access_item" t-on-click="() => this.openQuickAccess('products')">
                        <i class="fa fa-box"></i> Products
                    </button>
                    <button class="ult_quick_access_item" t-on-click="() => this.openQuickAccess('pricelist')">
                        <i class="fa fa-tags"></i> Pricelist
                    </button>
                    <button class="ult_quick_access_item" t-on-click="() => this.openQuickAccess('inventory')">
                        <i class="fa fa-warehouse"></i> Inventory
                    </button>
                    <button class="ult_quick_access_item" t-on-click="() => this.openQuickAccess('settings')">
                        <i class="fa fa-cog"></i> Settings
                    </button>
                </div>
                </div>
                </div>
                </div>
            </div>
            <nav class="ult_dashboard_navbar">
                <button class="ult_dashboard_nav_item" 
                        t-att-class="state.currentView === 'dashboard' ? 'ult_dashboard_nav_item active' : 'ult_dashboard_nav_item'"
                        t-on-click="() => this.switchView('dashboard')">
                    Dashboard
                </button>
                <button class="ult_dashboard_nav_item" 
                        t-att-class="state.currentView === 'users' ? 'ult_dashboard_nav_item active' : 'ult_dashboard_nav_item'"
                        t-on-click="() => this.switchView('users')">
                    Users
                </button>
                <button class="ult_dashboard_nav_item" 
                        t-att-class="state.currentView === 'products' ? 'ult_dashboard_nav_item active' : 'ult_dashboard_nav_item'"
                        t-on-click="() => this.switchView('products')">
                    Products
                </button>
                <button class="ult_dashboard_nav_item" 
                        t-att-class="state.currentView === 'orders' ? 'ult_dashboard_nav_item active' : 'ult_dashboard_nav_item'"
                        t-on-click="() => this.switchView('orders')">
                    Orders
                </button>
                <button class="ult_dashboard_nav_item" 
                        t-att-class="state.currentView === 'inventory' ? 'ult_dashboard_nav_item active' : 'ult_dashboard_nav_item'"
                        t-on-click="() => this.switchView('inventory')">
                    Inventaire
                </button>
                <button class="ult_dashboard_nav_item" 
                        t-att-class="state.currentView === 'customers' ? 'ult_dashboard_nav_item active' : 'ult_dashboard_nav_item'"
                        t-on-click="() => this.switchView('customers')">
                    Customers
                </button>
                <button class="ult_dashboard_nav_item" 
                        t-att-class="state.currentView === 'settings' ? 'ult_dashboard_nav_item active' : 'ult_dashboard_nav_item'"
                        t-on-click="() => this.switchView('settings')">
                    <i class="fa fa-cog"></i> Settings
                </button>
                <button class="btn btn-primary ult_dashboard_refresh_btn" 
                        t-on-click="refreshDashboard"
                        t-if="state.currentView === 'dashboard'">
                    <i class="fa fa-refresh"></i> Refresh
                </button>
            </nav>
        
        <!-- Dashboard Settings Bar (Edit Mode) -->
        <div class="ult_dashboard_settings_bar" t-if="state.currentView === 'dashboard'">
            <div class="ult_settings_group">
                <button class="ult_setting_btn" 
                        t-att-class="state.editMode ? 'ult_setting_btn active' : 'ult_setting_btn'"
                        t-on-click.stop="() => this.toggleEditMode()"
                        title="Toggle Edit Mode">
                    <i class="fa fa-edit"></i> Edit Mode
                </button>
            </div>
        </div>

        <!-- Settings View Content -->
        <div class="ult_settings_view" t-if="state.currentView === 'settings'">
            <div class="ult_settings_view_container">
                <div class="ult_settings_view_header">
                    <h1><i class="fa fa-cog"></i> Dashboard Settings</h1>
                    <p class="ult_settings_view_subtitle">Configure your dashboard preferences and parameters</p>
                </div>
                <div class="ult_settings_view_body">
                    <!-- Dashboard Name -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-tag"></i> Dashboard Name
                        </label>
                        <input type="text" 
                               class="form-control ult_setting_input" 
                               t-att-value="state.dashboardSettings.name"
                               t-on-input="(ev) => this.onSettingChange('name', ev.target.value)"
                               placeholder="Enter dashboard name"/>
                    </div>

                    <!-- Auto Refresh -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-refresh"></i> Auto Refresh
                        </label>
                        <div class="ult_setting_toggle">
                            <label class="ult_switch">
                                <input type="checkbox" 
                                       t-att-checked="state.dashboardSettings.autoRefresh"
                                       t-on-change="(ev) => this.onSettingChange('autoRefresh', ev.target.checked)"/>
                                <span class="ult_slider"></span>
                            </label>
                            <span class="ult_setting_toggle_label" t-esc="state.dashboardSettings.autoRefresh ? 'Enabled' : 'Disabled'"/>
                        </div>
                    </div>

                    <!-- Refresh Interval -->
                    <div class="ult_setting_field" t-if="state.dashboardSettings.autoRefresh">
                        <label class="ult_setting_label">
                            <i class="fa fa-clock-o"></i> Refresh Interval (seconds)
                        </label>
                        <input type="number" 
                               class="form-control ult_setting_input" 
                               t-att-value="state.dashboardSettings.refreshInterval"
                               t-on-input="(ev) => this.onSettingChange('refreshInterval', ev.target.value)"
                               min="10" 
                               max="3600"
                               step="10"/>
                        <small class="ult_setting_hint">Minimum: 10 seconds, Maximum: 3600 seconds (1 hour)</small>
                    </div>

                    <!-- Default Date Range -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-calendar"></i> Default Date Range
                        </label>
                        <select class="form-control ult_setting_select" 
                                t-att-value="state.dashboardSettings.defaultDateRange"
                                t-on-change="(ev) => this.onSettingChange('defaultDateRange', ev.target.value)">
                            <option value="today">Today</option>
                            <option value="yesterday">Yesterday</option>
                            <option value="last7days">Last 7 Days</option>
                            <option value="last30days">Last 30 Days</option>
                            <option value="thisMonth">This Month</option>
                            <option value="lastMonth">Last Month</option>
                            <option value="thisYear">This Year</option>
                            <option value="allTime">All Time</option>
                        </select>
                    </div>

                    <!-- Max Data Limit -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-database"></i> Max Data Limit (rows)
                        </label>
                        <input type="number" 
                               class="form-control ult_setting_input" 
                               t-att-value="state.dashboardSettings.maxDataLimit"
                               t-on-input="(ev) => this.onSettingChange('maxDataLimit', ev.target.value)"
                               min="100" 
                               max="10000"
                               step="100"/>
                        <small class="ult_setting_hint">Maximum number of rows to fetch per query (100-10000)</small>
                    </div>

                    <!-- Show Notifications -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-bell"></i> Show Notifications
                        </label>
                        <div class="ult_setting_toggle">
                            <label class="ult_switch">
                                <input type="checkbox" 
                                       t-att-checked="state.dashboardSettings.showNotifications"
                                       t-on-change="(ev) => this.onSettingChange('showNotifications', ev.target.checked)"/>
                                <span class="ult_slider"></span>
                            </label>
                            <span class="ult_setting_toggle_label" t-esc="state.dashboardSettings.showNotifications ? 'Enabled' : 'Disabled'"/>
                        </div>
                    </div>

                    <!-- Compact Mode -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-compress"></i> Compact Mode
                        </label>
                        <div class="ult_setting_toggle">
                            <label class="ult_switch">
                                <input type="checkbox" 
                                       t-att-checked="state.dashboardSettings.compactMode"
                                       t-on-change="(ev) => this.onSettingChange('compactMode', ev.target.checked)"/>
                                <span class="ult_slider"></span>
                            </label>
                            <span class="ult_setting_toggle_label" t-esc="state.dashboardSettings.compactMode ? 'Enabled' : 'Disabled'"/>
                        </div>
                        <small class="ult_setting_hint">Reduce spacing and padding for a more compact view</small>
                    </div>
                </div>
                <div class="ult_settings_view_footer">
                    <button class="btn btn-secondary" t-on-click="() => this.switchView('dashboard')">
                        Cancel
                    </button>
                    <button class="btn btn-primary" t-on-click="() => this.saveDashboardSettings()">
                        <i class="fa fa-save"></i> Save Settings
                    </button>
                </div>
            </div>
        </div>

        <!-- Settings Panel Modal (for backward compatibility, can be removed if not needed) -->
        <div class="ult_settings_modal" t-if="state.settingsPanelOpen and state.currentView !== 'settings'" t-on-click.self="() => this.state.settingsPanelOpen = false">
            <div class="ult_settings_modal_content">
                <div class="ult_settings_modal_header">
                    <h2><i class="fa fa-cog"></i> Dashboard Settings</h2>
                    <button class="ult_settings_modal_close" t-on-click="() => this.state.settingsPanelOpen = false">
                        <i class="fa fa-times"></i>
                    </button>
                </div>
                <div class="ult_settings_modal_body">
                    <!-- Dashboard Name -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-tag"></i> Dashboard Name
                        </label>
                        <input type="text" 
                               class="form-control ult_setting_input" 
                               t-att-value="state.dashboardSettings.name"
                               t-on-input="(ev) => this.onSettingChange('name', ev.target.value)"
                               placeholder="Enter dashboard name"/>
                    </div>

                    <!-- Auto Refresh -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-refresh"></i> Auto Refresh
                        </label>
                        <div class="ult_setting_toggle">
                            <label class="ult_switch">
                                <input type="checkbox" 
                                       t-att-checked="state.dashboardSettings.autoRefresh"
                                       t-on-change="(ev) => this.onSettingChange('autoRefresh', ev.target.checked)"/>
                                <span class="ult_slider"></span>
                            </label>
                            <span class="ult_setting_toggle_label" t-esc="state.dashboardSettings.autoRefresh ? 'Enabled' : 'Disabled'"/>
                        </div>
                    </div>

                    <!-- Refresh Interval -->
                    <div class="ult_setting_field" t-if="state.dashboardSettings.autoRefresh">
                        <label class="ult_setting_label">
                            <i class="fa fa-clock-o"></i> Refresh Interval (seconds)
                        </label>
                        <input type="number" 
                               class="form-control ult_setting_input" 
                               t-att-value="state.dashboardSettings.refreshInterval"
                               t-on-input="(ev) => this.onSettingChange('refreshInterval', ev.target.value)"
                               min="10" 
                               max="3600"
                               step="10"/>
                        <small class="ult_setting_hint">Minimum: 10 seconds, Maximum: 3600 seconds (1 hour)</small>
                    </div>

                    <!-- Default Date Range -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-calendar"></i> Default Date Range
                        </label>
                        <select class="form-control ult_setting_select" 
                                t-att-value="state.dashboardSettings.defaultDateRange"
                                t-on-change="(ev) => this.onSettingChange('defaultDateRange', ev.target.value)">
                            <option value="today">Today</option>
                            <option value="yesterday">Yesterday</option>
                            <option value="last7days">Last 7 Days</option>
                            <option value="last30days">Last 30 Days</option>
                            <option value="thisMonth">This Month</option>
                            <option value="lastMonth">Last Month</option>
                            <option value="thisYear">This Year</option>
                            <option value="allTime">All Time</option>
                        </select>
                    </div>

                    <!-- Max Data Limit -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-database"></i> Max Data Limit (rows)
                        </label>
                        <input type="number" 
                               class="form-control ult_setting_input" 
                               t-att-value="state.dashboardSettings.maxDataLimit"
                               t-on-input="(ev) => this.onSettingChange('maxDataLimit', ev.target.value)"
                               min="100" 
                               max="10000"
                               step="100"/>
                        <small class="ult_setting_hint">Maximum number of rows to fetch per query (100-10000)</small>
                    </div>

                    <!-- Show Notifications -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-bell"></i> Show Notifications
                        </label>
                        <div class="ult_setting_toggle">
                            <label class="ult_switch">
                                <input type="checkbox" 
                                       t-att-checked="state.dashboardSettings.showNotifications"
                                       t-on-change="(ev) => this.onSettingChange('showNotifications', ev.target.checked)"/>
                                <span class="ult_slider"></span>
                            </label>
                            <span class="ult_setting_toggle_label" t-esc="state.dashboardSettings.showNotifications ? 'Enabled' : 'Disabled'"/>
                        </div>
                    </div>

                    <!-- Compact Mode -->
                    <div class="ult_setting_field">
                        <label class="ult_setting_label">
                            <i class="fa fa-compress"></i> Compact Mode
                        </label>
                        <div class="ult_setting_toggle">
                            <label class="ult_switch">
                                <input type="checkbox" 
                                       t-att-checked="state.dashboardSettings.compactMode"
                                       t-on-change="(ev) => this.onSettingChange('compactMode', ev.target.checked)"/>
                                <span class="ult_slider"></span>
                            </label>
                            <span class="ult_setting_toggle_label" t-esc="state.dashboardSettings.compactMode ? 'Enabled' : 'Disabled'"/>
                        </div>
                        <small class="ult_setting_hint">Reduce spacing and padding for a more compact view</small>
                    </div>
                </div>
                <div class="ult_settings_modal_footer">
                    <button class="btn btn-secondary" t-on-click="() => this.state.settingsPanelOpen = false">
                        Cancel
                    </button>
                    <button class="btn btn-primary" t-on-click="() => this.saveDashboardSettings()">
                        <i class="fa fa-save"></i> Save Settings
                    </button>
                </div>
            </div>
        </div>
        
        <!-- Date Range Filter & Export -->
        <div class="ult_dashboard_date_filter_container" t-if="state.currentView === 'dashboard'">
            <DateRangeFilter t-props="{onDateRangeChange: (dateRange) => this.onDateRangeChange(dateRange)}"/>
            <div class="ult_dashboard_export_actions">
                <button class="btn btn-sm btn-success" t-on-click="() => this.exportDashboard('csv')" title="Export to CSV">
                    <i class="fa fa-file-csv"></i> CSV
                </button>
                <button class="btn btn-sm btn-success" t-on-click="() => this.exportDashboard('excel')" title="Export to Excel">
                    <i class="fa fa-file-excel"></i> Excel
                </button>
            </div>
        </div>
        
        <div class="ult_dashboard_content" t-if="!state.loading and state.currentView === 'dashboard'">
            <!-- Sales & POS Real-time KPIs -->
            <SalesPosKPIWidget t-props="{dateRange: state.dateRange}"/>
            
            <!-- Charts - Visual Analysis (Right after Sales & POS for better visibility) -->
            <div class="ult_dashboard_charts_grid" t-ref="charts_grid" t-if="state.chartWidgets.length > 0">
                <t t-foreach="state.chartWidgets" t-as="widget" t-key="widget.id">
                    <div class="ult_draggable_widget" 
                         t-attf-class="ult_draggable_widget ult_chart_size_#{state.chartSizes[widget.id] || widget.chart_size || 'half'}"
                         t-att-data-widget-id="widget.id"
                         t-att-data-widget-type="'chart'"
                         t-att-data-chart-size="state.chartSizes[widget.id] || widget.chart_size || 'half'"
                         draggable="true">
                        <div class="ult_widget_drag_handle" title="Drag to reorder">
                            <i class="fa fa-grip-vertical"></i>
                        </div>
                        <DashboardChart t-props="{widget: widget}"/>
                    </div>
                </t>
            </div>
            
            <!-- Margins Dashboard -->
            <MarginsKPIWidget/>
            
            <!-- Pricelist Control -->
            <PricelistControlWidget/>
            
            <!-- Cash & Payments -->
            <CashPaymentsWidget/>
            
            <!-- System Health -->
            <SystemHealthWidget/>
            
            <!-- KPI Tiles - Quick Metrics -->
            <div class="ult_dashboard_kpi_grid" t-ref="kpi_grid" t-if="state.kpiWidgets.length > 0">
                <t t-foreach="state.kpiWidgets" t-as="widget" t-key="widget.id">
                    <!-- Layout 1: Simple Number -->
                    <t t-if="widget.kpi_layout === 'layout_1'">
                        <div class="ult_kpi_tile ult_kpi_layout_1 ult_draggable_widget" 
                             t-att-data-widget-id="widget.id"
                             t-att-data-widget-type="'kpi'"
                             draggable="true">
                            <div class="ult_widget_drag_handle" title="Drag to reorder">
                                <i class="fa fa-grip-vertical"></i>
                            </div>
                            <div class="ult_kpi_header">
                                <t t-if="state.editMode and state.editingWidgetId === widget.id">
                                    <input type="text" 
                                           class="ult_widget_edit_input" 
                                           t-att-value="widget.name"
                                           t-on-blur="(ev) => this.saveWidgetName(widget, ev.target.value)"
                                           t-on-keydown="(ev) => this.handleWidgetNameKeydown(ev, widget)"
                                           t-ref="edit_input"
                                           autofocus="true"/>
                                </t>
                                <t t-else="">
                                    <span class="ult_kpi_title" 
                                          t-att-class="{'ult_editable': state.editMode}"
                                          t-on-click.stop="() => this.handleWidgetTitleClick(widget)"
                                          t-esc="widget.name"/>
                                </t>
                                <div class="ult_widget_actions">
                                    <button class="ult_widget_action_btn" 
                                            t-att-title="state.hiddenValues.has(widget.id) ? 'Show Values' : 'Hide Values'"
                                            t-on-click="() => this.toggleWidgetValues(widget.id)">
                                        <i class="fa" t-att-class="state.hiddenValues.has(widget.id) ? 'fa-eye-slash' : 'fa-eye'"></i>
                                    </button>
                                    <button class="ult_widget_action_btn" 
                                            title="Set Target"
                                            t-on-click="() => this.editKpiTarget(widget)">
                                        <i class="fa fa-bullseye"></i>
                                    </button>
                                </div>
                            </div>
                            <div class="ult_kpi_content" t-att-class="{'ult_values_hidden': state.hiddenValues.has(widget.id)}">
                                <div class="ult_kpi_main_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_value || widget.kpi_average || 0) : DashboardUtils.formatNumber(widget.kpi_value || widget.kpi_average || 0, 0)"/>
                            </div>
                            <div class="ult_kpi_footer" t-if="widget.kpi_target">
                                <span class="ult_kpi_target_label">vs Target </span>
                                <span class="ult_kpi_target_value" t-esc="DashboardUtils.isInfinity(widget.kpi_target) ? '∞' : (widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_target) : DashboardUtils.formatNumber(widget.kpi_target, 0))"/>
                            </div>
                        </div>
                    </t>
                    <!-- Layout 2: List View Grouped -->
                    <t t-elif="widget.kpi_layout === 'layout_2'">
                        <div class="ult_kpi_tile ult_kpi_layout_2 ult_draggable_widget" 
                             t-att-data-widget-id="widget.id"
                             t-att-data-widget-type="'kpi'"
                             draggable="true">
                            <div class="ult_widget_drag_handle" title="Drag to reorder">
                                <i class="fa fa-grip-vertical"></i>
                            </div>
                            <div class="ult_kpi_header">
                                <span class="ult_kpi_title" t-esc="widget.name"/>
                                <div class="ult_widget_actions">
                                    <button class="ult_widget_action_btn" 
                                            t-att-title="state.hiddenValues.has(widget.id) ? 'Show Values' : 'Hide Values'"
                                            t-on-click="() => this.toggleWidgetValues(widget.id)">
                                        <i class="fa" t-att-class="state.hiddenValues.has(widget.id) ? 'fa-eye-slash' : 'fa-eye'"></i>
                                    </button>
                                </div>
                            </div>
                            <div class="ult_kpi_content" t-att-class="{'ult_values_hidden': state.hiddenValues.has(widget.id)}">
                                <div class="ult_kpi_list_grouped" t-attf-id="kpi_list_2_#{widget.id}">
                                    <!-- List items will be loaded via JS -->
                                </div>
                            </div>
                        </div>
                    </t>
                    <!-- Layout 3: Previous vs Current -->
                    <t t-elif="widget.kpi_layout === 'layout_3'">
                        <div class="ult_kpi_tile ult_kpi_layout_3 ult_draggable_widget" 
                             t-att-data-widget-id="widget.id"
                             t-att-data-widget-type="'kpi'"
                             draggable="true">
                            <div class="ult_widget_drag_handle" title="Drag to reorder">
                                <i class="fa fa-grip-vertical"></i>
                            </div>
                            <div class="ult_kpi_header">
                                <span class="ult_kpi_title" t-esc="widget.name"/>
                                <div class="ult_widget_actions">
                                    <span class="ult_kpi_trend" t-if="widget.showTrend and widget.kpi_previous !== null and widget.kpi_previous !== undefined" t-att-style="'color: ' + DashboardUtils.formatTrend(widget.kpi_value || 0, widget.kpi_previous || 0).color">
                                        <span t-esc="DashboardUtils.formatTrend(widget.kpi_value || 0, widget.kpi_previous || 0).icon"/>
                                        <span t-esc="DashboardUtils.formatTrend(widget.kpi_value || 0, widget.kpi_previous || 0).percentage"/>
                                    </span>
                                    <button class="ult_widget_action_btn" 
                                            t-att-title="state.hiddenValues.has(widget.id) ? 'Show Values' : 'Hide Values'"
                                            t-on-click="() => this.toggleWidgetValues(widget.id)">
                                        <i class="fa" t-att-class="state.hiddenValues.has(widget.id) ? 'fa-eye-slash' : 'fa-eye'"></i>
                                    </button>
                                    <button class="ult_widget_action_btn" 
                                            title="Set Target"
                                            t-on-click="() => this.editKpiTarget(widget)">
                                        <i class="fa fa-bullseye"></i>
                                    </button>
                                </div>
                            </div>
                            <div class="ult_kpi_content" t-att-class="{'ult_values_hidden': state.hiddenValues.has(widget.id)}">
                                <div class="ult_kpi_previous">
                                    <span class="ult_kpi_label">Previous: </span>
                                    <span class="ult_kpi_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_previous || 0) : DashboardUtils.formatNumber(widget.kpi_previous || 0, 0)"/>
                                </div>
                                <div class="ult_kpi_current">
                                    <span class="ult_kpi_label">Current: </span>
                                    <span class="ult_kpi_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_value || 0) : DashboardUtils.formatNumber(widget.kpi_value || 0, 0)"/>
                                </div>
                                <div class="ult_kpi_sum">
                                    <span class="ult_kpi_label">Sum: </span>
                                    <span class="ult_kpi_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_sum || 0) : DashboardUtils.formatNumber(widget.kpi_sum || 0, 0)"/>
                                </div>
                            </div>
                        </div>
                    </t>
                    <!-- Layout 4: Sum with Count -->
                    <t t-elif="widget.kpi_layout === 'layout_4'">
                        <div class="ult_kpi_tile ult_kpi_layout_4 ult_draggable_widget" 
                             t-att-data-widget-id="widget.id"
                             t-att-data-widget-type="'kpi'"
                             draggable="true">
                            <div class="ult_widget_drag_handle" title="Drag to reorder">
                                <i class="fa fa-grip-vertical"></i>
                            </div>
                            <div class="ult_kpi_header">
                                <span class="ult_kpi_title" t-esc="widget.name"/>
                                <div class="ult_widget_actions">
                                    <button class="ult_widget_action_btn" 
                                            t-att-title="state.hiddenValues.has(widget.id) ? 'Show Values' : 'Hide Values'"
                                            t-on-click="() => this.toggleWidgetValues(widget.id)">
                                        <i class="fa" t-att-class="state.hiddenValues.has(widget.id) ? 'fa-eye-slash' : 'fa-eye'"></i>
                                    </button>
                                    <button class="ult_widget_action_btn" 
                                            title="Set Target"
                                            t-on-click="() => this.editKpiTarget(widget)">
                                        <i class="fa fa-bullseye"></i>
                                    </button>
                                </div>
                            </div>
                            <div class="ult_kpi_content" t-att-class="{'ult_values_hidden': state.hiddenValues.has(widget.id)}">
                                <div class="ult_kpi_sum">
                                    <span class="ult_kpi_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_sum || 0) : DashboardUtils.formatNumber(widget.kpi_sum || 0, 0)"/>
                                </div>
                                <div class="ult_kpi_count">
                                    <span class="ult_kpi_value" t-esc="DashboardUtils.formatNumber(widget.kpi_count || 0, 0)"/>
                                </div>
                            </div>
                        </div>
                    </t>
                    <!-- Layout 5: List View Un-Grouped -->
                    <t t-elif="widget.kpi_layout === 'layout_5'">
                        <div class="ult_kpi_tile ult_kpi_layout_5 ult_draggable_widget" 
                             t-att-data-widget-id="widget.id"
                             t-att-data-widget-type="'kpi'"
                             draggable="true">
                            <div class="ult_widget_drag_handle" title="Drag to reorder">
                                <i class="fa fa-grip-vertical"></i>
                            </div>
                            <div class="ult_kpi_header">
                                <span class="ult_kpi_title" t-esc="widget.name"/>
                                <div class="ult_widget_actions">
                                    <button class="ult_widget_action_btn" 
                                            t-att-title="state.hiddenValues.has(widget.id) ? 'Show Values' : 'Hide Values'"
                                            t-on-click="() => this.toggleWidgetValues(widget.id)">
                                        <i class="fa" t-att-class="state.hiddenValues.has(widget.id) ? 'fa-eye-slash' : 'fa-eye'"></i>
                                    </button>
                                </div>
                            </div>
                            <div class="ult_kpi_content" t-att-class="{'ult_values_hidden': state.hiddenValues.has(widget.id)}">
                                <div class="ult_kpi_list_ungrouped" t-attf-id="kpi_list_5_#{widget.id}">
                                    <!-- List items will be loaded via JS -->
                                </div>
                            </div>
                        </div>
                    </t>
                    <!-- Layout 6: List View Compact (NEW) -->
                    <t t-elif="widget.kpi_layout === 'layout_6'">
                        <div class="ult_kpi_tile ult_kpi_layout_6 ult_draggable_widget" 
                             t-att-data-widget-id="widget.id"
                             t-att-data-widget-type="'kpi'"
                             draggable="true">
                            <div class="ult_widget_drag_handle" title="Drag to reorder">
                                <i class="fa fa-grip-vertical"></i>
                            </div>
                            <div class="ult_kpi_header">
                                <span class="ult_kpi_title" t-esc="widget.name"/>
                                <div class="ult_widget_actions">
                                    <button class="ult_widget_action_btn" 
                                            t-att-title="state.hiddenValues.has(widget.id) ? 'Show Values' : 'Hide Values'"
                                            t-on-click="() => this.toggleWidgetValues(widget.id)">
                                        <i class="fa" t-att-class="state.hiddenValues.has(widget.id) ? 'fa-eye-slash' : 'fa-eye'"></i>
                                    </button>
                                </div>
                            </div>
                            <div class="ult_kpi_content" t-att-class="{'ult_values_hidden': state.hiddenValues.has(widget.id)}">
                                <div class="ult_kpi_list_compact" t-attf-id="kpi_list_6_#{widget.id}">
                                    <!-- Compact list items will be loaded via JS -->
                                </div>
                            </div>
                        </div>
                    </t>
                    <!-- Layout 7: List View Detailed (NEW) -->
                    <t t-elif="widget.kpi_layout === 'layout_7'">
                        <div class="ult_kpi_tile ult_kpi_layout_7 ult_draggable_widget" 
                             t-att-data-widget-id="widget.id"
                             t-att-data-widget-type="'kpi'"
                             draggable="true">
                            <div class="ult_widget_drag_handle" title="Drag to reorder">
                                <i class="fa fa-grip-vertical"></i>
                            </div>
                            <div class="ult_kpi_header">
                                <span class="ult_kpi_title" t-esc="widget.name"/>
                                <div class="ult_widget_actions">
                                    <button class="ult_widget_action_btn" 
                                            t-att-title="state.hiddenValues.has(widget.id) ? 'Show Values' : 'Hide Values'"
                                            t-on-click="() => this.toggleWidgetValues(widget.id)">
                                        <i class="fa" t-att-class="state.hiddenValues.has(widget.id) ? 'fa-eye-slash' : 'fa-eye'"></i>
                                    </button>
                                </div>
                            </div>
                            <div class="ult_kpi_content" t-att-class="{'ult_values_hidden': state.hiddenValues.has(widget.id)}">
                                <div class="ult_kpi_list_detailed" t-attf-id="kpi_list_7_#{widget.id}">
                                    <!-- Detailed list items will be loaded via JS -->
                                </div>
                            </div>
                        </div>
                    </t>
                    <!-- Default: Layout 1 -->
                    <t t-else="">
                        <div class="ult_kpi_tile ult_kpi_layout_1 ult_draggable_widget" 
                             t-att-data-widget-id="widget.id"
                             t-att-data-widget-type="'kpi'"
                             draggable="true">
                            <div class="ult_widget_drag_handle" title="Drag to reorder">
                                <i class="fa fa-grip-vertical"></i>
                            </div>
                            <div class="ult_kpi_header">
                                <span class="ult_kpi_title" t-esc="widget.name"/>
                                <div class="ult_widget_actions">
                                    <button class="ult_widget_action_btn" 
                                            t-att-title="state.hiddenValues.has(widget.id) ? 'Show Values' : 'Hide Values'"
                                            t-on-click="() => this.toggleWidgetValues(widget.id)">
                                        <i class="fa" t-att-class="state.hiddenValues.has(widget.id) ? 'fa-eye-slash' : 'fa-eye'"></i>
                                    </button>
                                    <button class="ult_widget_action_btn" 
                                            title="Set Target"
                                            t-on-click="() => this.editKpiTarget(widget)">
                                        <i class="fa fa-bullseye"></i>
                                    </button>
                                </div>
                            </div>
                            <div class="ult_kpi_content">
                                <div class="ult_kpi_main_value" t-esc="widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_value || widget.kpi_average || 0) : DashboardUtils.formatNumber(widget.kpi_value || widget.kpi_average || 0, 0)"/>
                            </div>
                            <div class="ult_kpi_footer" t-if="widget.kpi_target">
                                <span class="ult_kpi_target_label">vs Target </span>
                                <span class="ult_kpi_target_value" t-esc="DashboardUtils.isInfinity(widget.kpi_target) ? '∞' : (widget.isCurrency ? DashboardUtils.formatCurrency(widget.kpi_target) : DashboardUtils.formatNumber(widget.kpi_target, 0))"/>
                            </div>
                        </div>
                    </t>
                </t>
            </div>
            
            <!-- Tables - Detailed Data (At bottom for detailed analysis) -->
            <div class="ult_dashboard_tables_grid" t-ref="tables_grid" t-if="state.tableWidgets.length > 0">
                <t t-foreach="state.tableWidgets" t-as="widget" t-key="widget.id">
                    <div class="ult_draggable_widget" 
                         t-att-data-widget-id="widget.id"
                         t-att-data-widget-type="'table'"
                         draggable="true">
                        <div class="ult_widget_drag_handle" title="Drag to reorder">
                            <i class="fa fa-grip-vertical"></i>
                        </div>
                        <DashboardTable t-props="{widget: widget}"/>
                    </div>
                </t>
            </div>
            
            <!-- Empty State -->
            <div class="ult_dashboard_empty" t-if="state.kpiWidgets.length === 0 and state.chartWidgets.length === 0 and state.tableWidgets.length === 0">
                No widgets configured. Please create widgets in the dashboard configuration.
            </div>
        </div>
        <div class="ult_dashboard_loading" t-if="state.loading">
            Loading dashboard...
        </div>
        <div class="ult_dashboard_users_view" t-if="state.currentView === 'users'">
            <UsersDashboard/>
        </div>
        <div class="ult_dashboard_users_view" t-if="state.currentView === 'products'">
            <ProductsDashboard/>
        </div>
        <div class="ult_dashboard_users_view" t-if="state.currentView === 'orders'">
            <OrdersDashboard/>
        </div>
        <div class="ult_dashboard_users_view" t-if="state.currentView === 'inventory'">
            <InventoryDashboard/>
        </div>
        <div class="ult_dashboard_users_view" t-if="state.currentView === 'customers'">
            <CustomerAnalyticsDashboard/>
        </div>
    </div>
`;
DashboardController.components = {
    DashboardChart,
    DashboardTable,
    SalesPosKPIWidget,
    MarginsKPIWidget,
    PricelistControlWidget,
    CashPaymentsWidget,
    SystemHealthWidget,
    ProductsDashboard,
    OrdersDashboard,
    UsersDashboard,
    InventoryDashboard,
    CustomerAnalyticsDashboard,
    GlobalSearchBar,
    DateRangeFilter,
    NotificationsCenter,
    QuickActionsPanel,
};
DashboardController.props = {
    action: { type: Object, optional: true },
    actionId: { type: Number, optional: true },
    className: { type: String, optional: true },
    globalState: { type: Object, optional: true },
};

// Register the component as a client action
// In Odoo 16, client actions are registered directly as the component class
try {
    registry.category("actions").add("ult_dashboard_main", DashboardController);
    console.log("✅ Dashboard controller registered successfully as 'ult_dashboard_main'");
} catch (error) {
    console.error("❌ Error registering dashboard controller:", error);
    console.error("Error stack:", error.stack);
    // Re-throw to ensure we see the error
    throw error;
}
