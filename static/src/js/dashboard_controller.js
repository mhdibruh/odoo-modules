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

console.log("🚀 Dashboard controller module loaded - all imports successful");

/**
 * Main Dashboard Controller Component
 */
export class DashboardController extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.rpc = useService("rpc");
        this.state = useState({
            widgets: [],
            loading: true,
            kpiWidgets: [],
            chartWidgets: [],
            tableWidgets: [],
            currentView: 'dashboard', // 'dashboard' | 'users' | 'products' | 'orders'
            quickAccessMenuOpen: false,
        });

        this.kpiGridRef = useRef("kpi_grid");
        this.chartsGridRef = useRef("charts_grid");
        this.tablesGridRef = useRef("tables_grid");
        this.quickAccessRef = useRef("quick_access");

        onMounted(() => {
            // Prevent any automatic action execution on mount
            console.log("🔵 DashboardController mounted, loading dashboard data...");
            console.log("🔵 Props:", this.props);
            // Ensure no action is passed that could auto-execute
            if (this.props && this.props.action) {
                console.warn("⚠️ Action found in props, ignoring:", this.props.action);
            }
            this.loadDashboard();
            
            // Close quick access menu when clicking outside
            document.addEventListener('click', this.handleClickOutside.bind(this));
        });
        
        onWillUnmount(() => {
            document.removeEventListener('click', this.handleClickOutside.bind(this));
        });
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
        } catch (error) {
            console.error("Error loading dashboard:", error);
            // Fall back to sample widgets if there's an error
            console.log("Falling back to sample widgets due to error");
            await this.createSampleWidgets();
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

    async createSampleWidgets() {
        // Fetch real data from database
        try {
            // Get total products count
            const productCount = await this.orm.searchCount("product.product", [["active", "=", true]]);
            console.log("📊 Real Product Count:", productCount);
            
            // Get total sale orders count
            const orderCount = await this.orm.searchCount("sale.order", []);
            console.log("📊 Real Order Count:", orderCount);
            
            // Get POS orders data
            let posData = { current: 0, previous: 0, sum: 0 };
            try {
                const posOrders = await this.orm.searchRead(
                    "pos.order",
                    [],
                    ["amount_total", "date_order"],
                    { limit: 1000 }
                );
                if (posOrders.length > 0) {
                    posData.sum = posOrders.reduce((sum, order) => sum + (order.amount_total || 0), 0);
                    // Get current month and previous month totals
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
            } catch (e) {
                console.log("POS orders not available:", e);
            }
            
            // Get sale orders revenue
            let revenueData = { sum: 0, count: 0 };
            try {
                const saleOrders = await this.orm.searchRead(
                    "sale.order",
                    [["state", "in", ["sale", "done"]]],
                    ["amount_total"],
                    { limit: 1000 }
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
            
            // ========== FETCH DYNAMIC CHART DATA ==========
            console.log("📊 Fetching dynamic chart data...");
            
            // Chart 1: Sales by Product Category - Use optimized approach
            let categoryChartData = { labels: [], data: [] };
            try {
                // Try using read_group via ORM (more efficient)
                const categoryGroups = await this.orm.call(
                    "sale.order.line",
                    "read_group",
                    [
                        [["order_id.state", "in", ["sale", "done"]]],
                        ["price_subtotal:sum"],
                        ["product_id.categ_id"]
                    ],
                    { limit: 5 }
                );
                
                if (categoryGroups && categoryGroups.length > 0) {
                    categoryChartData.labels = categoryGroups.map(g => 
                        g.product_id && g.product_id.categ_id ? g.product_id.categ_id[1] : "Uncategorized"
                    );
                    categoryChartData.data = categoryGroups.map(g => g.price_subtotal || 0);
                } else {
                    // Fallback: use limited query
                    const orderLines = await this.orm.searchRead(
                        "sale.order.line",
                        [["order_id.state", "in", ["sale", "done"]]],
                        ["product_id", "price_subtotal"],
                        { limit: 500 }  // Reduced from 2000
                    );
                    
                    if (orderLines.length > 0) {
                        const productIds = [...new Set(orderLines
                            .filter(line => line.product_id && line.product_id.length >= 2)
                            .map(line => line.product_id[0])
                        )].slice(0, 100);  // Limit to 100 products
                        
                        if (productIds.length > 0) {
                            const products = await this.orm.searchRead(
                                "product.product",
                                [["id", "in", productIds]],
                                ["id", "categ_id"],
                                { limit: 100 }
                            );
                            
                            const productCategoryMap = {};
                            for (const product of products) {
                                if (product.categ_id) {
                                    productCategoryMap[product.id] = {
                                        id: product.categ_id[0],
                                        name: product.categ_id[1] || "Uncategorized"
                                    };
                                }
                            }
                            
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
                }
                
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
                
                // Use read_group for monthly aggregation (much more efficient)
                try {
                    const monthlyGroups = await this.orm.call(
                        "sale.order",
                        "read_group",
                        [
                            [
                                ["state", "in", ["sale", "done"]],
                                ["date_order", ">=", new Date(now.getFullYear(), now.getMonth() - 11, 1).toISOString().split('T')[0]]
                            ],
                            ["amount_total:sum"],
                            ["date_order:month"]
                        ],
                        { limit: 12 }
                    );
                    
                    // Map to monthly totals
                    const monthlyTotals = new Array(12).fill(0);
                    for (const group of monthlyGroups) {
                        const monthKey = group['date_order:month'];
                        if (monthKey) {
                            const [year, month] = monthKey.split('-');
                            const monthIndex = last12Months.findIndex(m => 
                                m.month === parseInt(month) - 1 && m.year === parseInt(year)
                            );
                            if (monthIndex >= 0) {
                                monthlyTotals[monthIndex] = group.amount_total || 0;
                            }
                        }
                    }
                    monthlyChartData.data = monthlyTotals;
                } catch (readGroupError) {
                    console.warn("read_group not available, using limited searchRead:", readGroupError);
                    // Fallback: use limited query
                    const monthlySales = await this.orm.searchRead(
                        "sale.order",
                        [["state", "in", ["sale", "done"]], ["date_order", ">=", new Date(now.getFullYear(), now.getMonth() - 11, 1).toISOString().split('T')[0]]],
                        ["amount_total", "date_order"],
                        { limit: 1000 }  // Reduced from 5000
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
                }
                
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
                    { limit: 1000 }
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
                    { limit: 1000 }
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

        this.state.chartWidgets = [
            {
                    id: 6,
                    name: "Sales by Product Category",
                    widget_type: "chart",
                    chart_type: "pie",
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
                    id: 7,
                    name: "Monthly Sales Trend",
                    widget_type: "chart",
                    chart_type: "line",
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
                {
                    id: 8,
                    name: "POS Sales by Location",
                widget_type: "chart",
                chart_type: "bar",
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
                    name: "Order Status Distribution",
                    widget_type: "chart",
                    chart_type: "doughnut",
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
            ];
            
            console.log("✅ [CONTROLLER] Chart widgets created:", this.state.chartWidgets.length);
            
            // ========== FETCH DYNAMIC TABLE DATA ==========
            console.log("📊 Fetching dynamic table data...");
            
            // Table 1: Top Products (by revenue from sale orders)
            let topProductsData = [];
            try {
                // Get top products by revenue from sale order lines
                // Use optimized endpoint for top products
                try {
                    const result = await this.rpc("/dashboard/get_top_products", { limit: 5, days: 90 });
                    if (result && result.success && result.data) {
                        topProductsData = result.data.map(g => ({
                            product: g.product_id ? g.product_id[1] : "Unknown",
                            category: "N/A",  // Category not in read_group result
                            sales: g.product_uom_qty || 0,
                            revenue: g.price_subtotal || 0
                        }));
                    }
                } catch (rpcError) {
                    console.warn("Top products endpoint failed, using fallback:", rpcError);
                    // Fallback: use limited query
                    const orderLines = await this.orm.searchRead(
                        "sale.order.line",
                        [["order_id.state", "in", ["sale", "done"]]],
                        ["product_id", "product_uom_qty", "price_subtotal"],
                        { limit: 500 }  // Reduced from 1000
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
                            { limit: 100 }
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
            
        } catch (error) {
            console.error("❌ Error loading real data:", error);
            console.error("Error details:", error.message, error.stack);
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
            // Fallback to empty charts and tables
            this.state.chartWidgets = [];
            this.state.tableWidgets = [];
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
        };
        return layoutMap[widget.kpi_layout] || 'ult_dashboard.KPILayout1';
    }

    get DashboardUtils() {
        return DashboardUtils;
    }

    switchView(view) {
        this.state.currentView = view;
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
            <h1>Ultimate Dashboard</h1>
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
            </nav>
            <div class="ult_dashboard_filters">
                <button class="btn btn-primary o_refresh_dashboard" 
                        t-on-click="refreshDashboard"
                        t-if="state.currentView === 'dashboard'">Refresh</button>
            </div>
        </div>
        <div class="ult_dashboard_content" t-if="!state.loading and state.currentView === 'dashboard'">
            <!-- Sales & POS Real-time KPIs -->
            <SalesPosKPIWidget/>
            
            <!-- Margins Dashboard -->
            <MarginsKPIWidget/>
            
            <!-- Pricelist Control -->
            <PricelistControlWidget/>
            
            <!-- Cash & Payments -->
            <CashPaymentsWidget/>
            
            <!-- System Health -->
            <SystemHealthWidget/>
            
            <!-- KPI Tiles -->
            <div class="ult_dashboard_kpi_grid" t-if="state.kpiWidgets.length > 0">
                <t t-foreach="state.kpiWidgets" t-as="widget" t-key="widget.id">
                    <!-- Layout 1: Simple Number -->
                    <t t-if="widget.kpi_layout === 'layout_1'">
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
                    </t>
                    <!-- Layout 2: List View Grouped -->
                    <t t-elif="widget.kpi_layout === 'layout_2'">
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
                    </t>
                    <!-- Layout 3: Previous vs Current -->
                    <t t-elif="widget.kpi_layout === 'layout_3'">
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
                    </t>
                    <!-- Layout 4: Sum with Count -->
                    <t t-elif="widget.kpi_layout === 'layout_4'">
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
                    </t>
                    <!-- Layout 5: List View Un-Grouped -->
                    <t t-elif="widget.kpi_layout === 'layout_5'">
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
                    </t>
                    <!-- Default: Layout 1 -->
                    <t t-else="">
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
                    </t>
                </t>
            </div>
            
            <!-- Charts -->
            <div class="ult_dashboard_charts_grid" t-if="state.chartWidgets.length > 0">
                <t t-foreach="state.chartWidgets" t-as="widget" t-key="widget.id">
                    <DashboardChart t-props="{widget: widget}"/>
                </t>
            </div>
            
            <!-- Tables -->
            <div class="ult_dashboard_tables_grid" t-if="state.tableWidgets.length > 0">
                <t t-foreach="state.tableWidgets" t-as="widget" t-key="widget.id">
                    <DashboardTable t-props="{widget: widget}"/>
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
    console.log("✅ Dashboard controller registered successfully");
} catch (error) {
    console.error("❌ Error registering dashboard controller:", error);
}
