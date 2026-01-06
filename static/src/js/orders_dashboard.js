/** @odoo-module **/

import { Component, onMounted, useState, useRef, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

export class OrdersDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.rpc = useService("rpc");
        this.state = useState({
            loading: true,
            ordersAnalytics: {
                totalOrders: 0,
                quotations: 0,
                confirmedOrders: 0,
                doneOrders: 0,
                cancelledOrders: 0,
                totalAmount: 0,
                avgAmount: 0,
            },
            recentOrders: [],
            topCustomers: [],
            chartData: {
                ordersOverTime: null,
                ordersByStatus: null,
                revenueTrend: null,
                monthlyRevenue: null,
                topProductsBySales: null,
                topCustomersByOrders: null,
            },
        });

        this.ordersOverTimeChartRef = useRef("ordersOverTimeChart");
        this.ordersByStatusChartRef = useRef("ordersByStatusChart");
        this.revenueTrendChartRef = useRef("revenueTrendChart");
        this.monthlyRevenueChartRef = useRef("monthlyRevenueChart");
        this.topProductsBySalesChartRef = useRef("topProductsBySalesChart");
        this.topCustomersByOrdersChartRef = useRef("topCustomersByOrdersChart");
        
        this.ordersOverTimeChart = null;
        this.ordersByStatusChart = null;
        this.revenueTrendChart = null;
        this.monthlyRevenueChart = null;
        this.topProductsBySalesChart = null;
        this.topCustomersByOrdersChart = null;

        onMounted(() => {
            this.loadOrdersData();
        });
    }

    async loadOrdersData() {
        try {
            this.state.loading = true;
            await this.loadOrdersAnalytics();
            await this.loadRecentOrders();
            await this.loadTopCustomers();
            await this.loadChartData();
        } catch (error) {
            console.error("❌ Erreur lors du chargement des données commandes :", error);
        } finally {
            this.state.loading = false;
            // Render charts after data is loaded
            setTimeout(() => {
                this.renderCharts();
            }, 100);
        }
    }

    async loadOrdersAnalytics() {
        try {
            console.log("🔵 Chargement des statistiques commandes...");

            // Use optimized backend endpoint (single read_group query instead of 5 searchCount)
            try {
                const result = await this.rpc("/dashboard/get_orders_analytics", {});
                
                if (result && result.success && result.data) {
                    this.state.ordersAnalytics = {
                        totalOrders: result.data.total_orders || 0,
                        quotations: result.data.quotations || 0,
                        confirmedOrders: result.data.confirmed_orders || 0,
                        doneOrders: result.data.done_orders || 0,
                        cancelledOrders: result.data.cancelled_orders || 0,
                        totalAmount: result.data.total_amount || 0,
                        avgAmount: result.data.avg_amount || 0,
                    };
                    console.log("✅ Statistiques commandes chargées (optimized) :", this.state.ordersAnalytics);
                    return;
                }
            } catch (rpcError) {
                console.warn("⚠️ Error calling optimized endpoint, using fallback:", rpcError);
            }

            // Fallback: use individual queries (slower but works)
            const totalOrders = await this.orm.searchCount("sale.order", []);
            const quotations = await this.orm.searchCount("sale.order", [["state", "in", ["draft", "sent"]]]);
            const confirmedOrders = await this.orm.searchCount("sale.order", [["state", "=", "sale"]]);
            const doneOrders = await this.orm.searchCount("sale.order", [["state", "=", "done"]]);
            const cancelledOrders = await this.orm.searchCount("sale.order", [["state", "=", "cancel"]]);

            // Use read_group for amount calculation (more efficient than loading 500 records)
            const amountGroups = await this.orm.call(
                "sale.order",
                "read_group",
                [
                    [["state", "in", ["sale", "done"]]],
                    ["amount_total:sum"],
                    []
                ]
            );
            const totalAmount = amountGroups[0]?.amount_total || 0;
            const confirmedCount = confirmedOrders + doneOrders;
            const avgAmount = confirmedCount > 0 ? totalAmount / confirmedCount : 0;

            this.state.ordersAnalytics = {
                totalOrders,
                quotations,
                confirmedOrders,
                doneOrders,
                cancelledOrders,
                totalAmount,
                avgAmount,
            };

            console.log("✅ Statistiques commandes chargées (fallback) :", this.state.ordersAnalytics);
        } catch (error) {
            console.error("❌ Erreur lors du chargement des statistiques commandes :", error);
        }
    }

    async loadRecentOrders() {
        try {
            console.log("🔵 Chargement des commandes récentes...");
            const orders = await this.orm.searchRead(
                "sale.order",
                [],
                ["name", "partner_id", "date_order", "amount_total", "state"],
                { limit: 15, order: "date_order desc" }
            );

            this.state.recentOrders = orders.map(o => ({
                id: o.id,
                name: o.name || "N/A",
                customer: o.partner_id ? o.partner_id[1] : "Client inconnu",
                date: o.date_order ? o.date_order.split(" ")[0] : "N/A",
                amount: o.amount_total || 0,
                state: o.state || "draft",
            }));

            console.log("✅ Commandes récentes chargées :", this.state.recentOrders.length);
        } catch (error) {
            console.error("❌ Erreur lors du chargement des commandes récentes :", error);
            this.state.recentOrders = [];
        }
    }

    async loadTopCustomers() {
        try {
            console.log("🔵 Chargement des meilleurs clients...");
            
            // Use optimized backend endpoint (read_group instead of loading 2000 records)
            try {
                const result = await this.rpc("/dashboard/get_top_customers", {
                    limit: 10,
                    days: 90,
                    by_revenue: true
                });
                
                if (result && result.success && result.data) {
                    this.state.topCustomers = result.data.map(g => ({
                        id: g.partner_id ? g.partner_id[0] : null,
                        name: g.partner_id ? g.partner_id[1] : "Unknown",
                        totalAmount: g.amount_total || 0,
                        ordersCount: g.partner_id_count || 0,
                    })).filter(c => c.id !== null);
                    
                    console.log("✅ Meilleurs clients chargés (optimized) :", this.state.topCustomers.length);
                    return;
                }
            } catch (rpcError) {
                console.warn("⚠️ Error calling optimized endpoint, using fallback:", rpcError);
            }

            // Fallback: use limited query
            const orders = await this.orm.searchRead(
                "sale.order",
                [["state", "in", ["sale", "done"]]],
                ["partner_id", "amount_total"],
                { limit: 500 }  // Reduced from 2000
            );

            const customerMap = {};
            for (const o of orders) {
                if (!o.partner_id || o.partner_id.length < 2) {
                    continue;
                }
                const partnerId = o.partner_id[0];
                const partnerName = o.partner_id[1];
                if (!customerMap[partnerId]) {
                    customerMap[partnerId] = {
                        id: partnerId,
                        name: partnerName,
                        totalAmount: 0,
                        ordersCount: 0,
                    };
                }
                customerMap[partnerId].totalAmount += o.amount_total || 0;
                customerMap[partnerId].ordersCount += 1;
            }

            this.state.topCustomers = Object.values(customerMap)
                .sort((a, b) => b.totalAmount - a.totalAmount)
                .slice(0, 10);

            console.log("✅ Meilleurs clients chargés (fallback) :", this.state.topCustomers.length);
        } catch (error) {
            console.error("❌ Erreur lors du chargement des meilleurs clients :", error);
            this.state.topCustomers = [];
        }
    }

    async loadChartData() {
        try {
            console.log("🔵 Chargement des données pour les graphiques (optimized)...");
            
            // Use optimized backend endpoints for all charts
            const chartPromises = [
                // 1. Orders over time
                this.rpc("/dashboard/get_chart_data_optimized", {
                    chart_type: 'orders_over_time',
                    days: 30
                }).then(result => {
                    if (result && result.success && result.data) {
                        this.state.chartData.ordersOverTime = result.data;
                    }
                }).catch(err => {
                    console.warn("⚠️ Error loading orders_over_time chart:", err);
                }),

                // 2. Orders by status
                this.rpc("/dashboard/get_chart_data_optimized", {
                    chart_type: 'orders_by_status',
                    days: 30
                }).then(result => {
                    if (result && result.success && result.data) {
                        // Map status labels to French
                        const statusMap = {
                            'draft': 'Brouillon',
                            'sent': 'Envoyé',
                            'sale': 'Confirmé',
                            'done': 'Terminé',
                            'cancel': 'Annulé'
                        };
                        this.state.chartData.ordersByStatus = {
                            labels: result.data.labels.map(s => statusMap[s] || s),
                            data: result.data.data
                        };
                    }
                }).catch(err => {
                    console.warn("⚠️ Error loading orders_by_status chart:", err);
                }),

                // 3. Revenue trend
                this.rpc("/dashboard/get_chart_data_optimized", {
                    chart_type: 'revenue_trend',
                    days: 30
                }).then(result => {
                    if (result && result.success && result.data) {
                        this.state.chartData.revenueTrend = result.data;
                    }
                }).catch(err => {
                    console.warn("⚠️ Error loading revenue_trend chart:", err);
                }),

                // 4. Monthly revenue
                this.rpc("/dashboard/get_monthly_revenue", {
                    months: 12
                }).then(result => {
                    if (result && result.success && result.data) {
                        const monthNames = ["Jan", "Fév", "Mar", "Avr", "Mai", "Jun", "Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"];
                        this.state.chartData.monthlyRevenue = {
                            labels: result.data.map(g => {
                                const dateStr = g['date_order:month'] || '';
                                if (dateStr) {
                                    const [year, month] = dateStr.split('-');
                                    return `${monthNames[parseInt(month) - 1]} ${year}`;
                                }
                                return '';
                            }).filter(l => l),
                            data: result.data.map(g => g['amount_total'] || 0)
                        };
                    }
                }).catch(err => {
                    console.warn("⚠️ Error loading monthly_revenue chart:", err);
                }),

                // 5. Top products by sales
                this.rpc("/dashboard/get_chart_data_optimized", {
                    chart_type: 'top_products_by_sales',
                    days: 30
                }).then(result => {
                    if (result && result.success && result.data) {
                        this.state.chartData.topProductsBySales = {
                            labels: result.data.labels.map(l => l.length > 25 ? l.substring(0, 25) + "..." : l),
                            data: result.data.data
                        };
                    }
                }).catch(err => {
                    console.warn("⚠️ Error loading top_products_by_sales chart:", err);
                }),

                // 6. Top customers by orders
                this.rpc("/dashboard/get_chart_data_optimized", {
                    chart_type: 'top_customers_by_orders',
                    days: 90  // Use 90 days for better data
                }).then(result => {
                    if (result && result.success && result.data) {
                        this.state.chartData.topCustomersByOrders = {
                            labels: result.data.labels.map(l => l.length > 25 ? l.substring(0, 25) + "..." : l),
                            data: result.data.data
                        };
                    }
                }).catch(err => {
                    console.warn("⚠️ Error loading top_customers_by_orders chart:", err);
                }),
            ];

            // Wait for all chart data to load
            await Promise.all(chartPromises);

            console.log("✅ Données graphiques chargées (optimized)");
        } catch (error) {
            console.error("❌ Erreur lors du chargement des données graphiques :", error);
            // Initialize empty chart data on error
            this.state.chartData = {
                ordersOverTime: { labels: [], data: [] },
                ordersByStatus: { labels: [], data: [] },
                revenueTrend: { labels: [], data: [] },
                monthlyRevenue: { labels: [], data: [] },
                topProductsBySales: { labels: [], data: [] },
                topCustomersByOrders: { labels: [], data: [] },
            };
        }
    }

    renderCharts() {
        if (!window.Chart) {
            console.warn("Chart.js not available");
            return;
        }

        // Orders over time chart
        if (this.state.chartData.ordersOverTime && this.ordersOverTimeChartRef.el) {
            const ctx = this.ordersOverTimeChartRef.el.getContext('2d');
            if (this.ordersOverTimeChart) {
                this.ordersOverTimeChart.destroy();
            }
            this.ordersOverTimeChart = new window.Chart(ctx, {
                type: 'line',
                data: {
                    labels: this.state.chartData.ordersOverTime.labels,
                    datasets: [{
                        label: 'Nombre de commandes',
                        data: this.state.chartData.ordersOverTime.data,
                        borderColor: '#667eea',
                        backgroundColor: 'rgba(102, 126, 234, 0.1)',
                        tension: 0.4,
                        fill: true,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true, position: 'top' },
                        title: { display: false },
                    },
                    scales: {
                        y: { beginAtZero: true },
                    },
                },
            });
        }

        // Orders by status chart
        if (this.state.chartData.ordersByStatus && this.ordersByStatusChartRef.el) {
            const ctx = this.ordersByStatusChartRef.el.getContext('2d');
            if (this.ordersByStatusChart) {
                this.ordersByStatusChart.destroy();
            }
            this.ordersByStatusChart = new window.Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: this.state.chartData.ordersByStatus.labels,
                    datasets: [{
                        data: this.state.chartData.ordersByStatus.data,
                        backgroundColor: [
                            '#ffc107',
                            '#17a2b8',
                            '#28a745',
                            '#007bff',
                            '#dc3545',
                        ],
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true, position: 'right' },
                    },
                },
            });
        }

        // Revenue trend chart
        if (this.state.chartData.revenueTrend && this.revenueTrendChartRef.el) {
            const ctx = this.revenueTrendChartRef.el.getContext('2d');
            if (this.revenueTrendChart) {
                this.revenueTrendChart.destroy();
            }
            this.revenueTrendChart = new window.Chart(ctx, {
                type: 'line',
                data: {
                    labels: this.state.chartData.revenueTrend.labels,
                    datasets: [{
                        label: 'Chiffre d\'affaires',
                        data: this.state.chartData.revenueTrend.data,
                        borderColor: '#28a745',
                        backgroundColor: 'rgba(40, 167, 69, 0.1)',
                        tension: 0.4,
                        fill: true,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true, position: 'top' },
                        tooltip: {
                            callbacks: {
                                label: (context) => {
                                    return `CA: ${DashboardUtils.formatCurrency(context.parsed.y)}`;
                                },
                            },
                        },
                    },
                    scales: {
                        y: { beginAtZero: true },
                    },
                },
            });
        }

        // Monthly revenue chart
        if (this.state.chartData.monthlyRevenue && this.monthlyRevenueChartRef.el) {
            const ctx = this.monthlyRevenueChartRef.el.getContext('2d');
            if (this.monthlyRevenueChart) {
                this.monthlyRevenueChart.destroy();
            }
            this.monthlyRevenueChart = new window.Chart(ctx, {
                type: 'bar',
                data: {
                    labels: this.state.chartData.monthlyRevenue.labels,
                    datasets: [{
                        label: 'Chiffre d\'affaires mensuel',
                        data: this.state.chartData.monthlyRevenue.data,
                        backgroundColor: 'rgba(102, 126, 234, 0.8)',
                        borderColor: '#667eea',
                        borderWidth: 1,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true, position: 'top' },
                        tooltip: {
                            callbacks: {
                                label: (context) => {
                                    return `CA: ${DashboardUtils.formatCurrency(context.parsed.y)}`;
                                },
                            },
                        },
                    },
                    scales: {
                        y: { beginAtZero: true },
                    },
                },
            });
        }

        // Top products by sales chart
        if (this.state.chartData.topProductsBySales && this.topProductsBySalesChartRef.el) {
            const ctx = this.topProductsBySalesChartRef.el.getContext('2d');
            if (this.topProductsBySalesChart) {
                this.topProductsBySalesChart.destroy();
            }
            this.topProductsBySalesChart = new window.Chart(ctx, {
                type: 'bar',
                data: {
                    labels: this.state.chartData.topProductsBySales.labels,
                    datasets: [{
                        label: 'Chiffre d\'affaires',
                        data: this.state.chartData.topProductsBySales.data,
                        backgroundColor: 'rgba(102, 126, 234, 0.8)',
                        borderColor: '#667eea',
                        borderWidth: 1,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    indexAxis: 'y',
                    plugins: {
                        legend: { display: true, position: 'top' },
                        tooltip: {
                            callbacks: {
                                label: (context) => {
                                    return `CA: ${DashboardUtils.formatCurrency(context.parsed.x)}`;
                                },
                            },
                        },
                    },
                    scales: {
                        x: { beginAtZero: true },
                    },
                },
            });
        }

        // Top customers by orders chart
        if (this.state.chartData.topCustomersByOrders && this.topCustomersByOrdersChartRef.el) {
            const ctx = this.topCustomersByOrdersChartRef.el.getContext('2d');
            if (this.topCustomersByOrdersChart) {
                this.topCustomersByOrdersChart.destroy();
            }
            this.topCustomersByOrdersChart = new window.Chart(ctx, {
                type: 'bar',
                data: {
                    labels: this.state.chartData.topCustomersByOrders.labels,
                    datasets: [{
                        label: 'Nombre de commandes',
                        data: this.state.chartData.topCustomersByOrders.data,
                        backgroundColor: 'rgba(40, 167, 69, 0.8)',
                        borderColor: '#28a745',
                        borderWidth: 1,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    indexAxis: 'y',
                    plugins: {
                        legend: { display: true, position: 'top' },
                        tooltip: {
                            callbacks: {
                                label: (context) => {
                                    return `Commandes: ${context.parsed.x}`;
                                },
                            },
                        },
                    },
                    scales: {
                        x: { beginAtZero: true },
                    },
                },
            });
        }
    }

    async refreshData() {
        await this.loadOrdersData();
    }

    async openOrderForm(orderId) {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: "Commande",
            res_model: "sale.order",
            res_id: orderId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    async createOrder() {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: "Nouvelle commande",
            res_model: "sale.order",
            views: [[false, "form"]],
            target: "current",
        });
    }

    async openOrdersList() {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: "Commandes",
            res_model: "sale.order",
            views: [[false, "tree"], [false, "form"]],
            target: "current",
        });
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

OrdersDashboard.template = xml`
    <div class="ult_users_dashboard_container">
        <div class="ult_users_dashboard_header">
            <h1>Tableau de bord Commandes</h1>
            <div class="ult_users_dashboard_actions">
                <button class="btn btn-primary" t-on-click="refreshData">Actualiser</button>
                <button class="btn btn-success" t-on-click="createOrder">Créer une commande</button>
                <button class="btn btn-info" t-on-click="openOrdersList">Ouvrir la liste complète</button>
            </div>
        </div>

        <div class="ult_users_dashboard_content" t-if="!state.loading">
            <!-- Statistiques globales commandes -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Analytique Commandes</h2>
                <div class="ult_users_analytics_grid">
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon total">
                            <i class="fa fa-file-invoice"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Commandes totales</div>
                            <div class="ult_users_analytics_value" t-esc="state.ordersAnalytics.totalOrders"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon active">
                            <i class="fa fa-file-alt"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Devis / Brouillons</div>
                            <div class="ult_users_analytics_value" t-esc="state.ordersAnalytics.quotations"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon admin">
                            <i class="fa fa-check-circle"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Commandes confirmées</div>
                            <div class="ult_users_analytics_value" t-esc="state.ordersAnalytics.confirmedOrders"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon internal">
                            <i class="fa fa-box-open"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Commandes terminées</div>
                            <div class="ult_users_analytics_value" t-esc="state.ordersAnalytics.doneOrders"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon inactive">
                            <i class="fa fa-times-circle"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Commandes annulées</div>
                            <div class="ult_users_analytics_value" t-esc="state.ordersAnalytics.cancelledOrders"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon portal">
                            <i class="fa fa-euro-sign"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">CA total (vente/done)</div>
                            <div class="ult_users_analytics_value" t-esc="DashboardUtils.formatCurrency(state.ordersAnalytics.totalAmount)"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon internal">
                            <i class="fa fa-receipt"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Montant moyen par commande</div>
                            <div class="ult_users_analytics_value" t-esc="DashboardUtils.formatCurrency(state.ordersAnalytics.avgAmount)"/>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Charts Section -->
            <div class="ult_orders_charts_grid">
                <div class="ult_orders_chart_card">
                    <h3 class="ult_orders_chart_title">Évolution des commandes (30 derniers jours)</h3>
                    <div class="ult_orders_chart_container">
                        <canvas t-ref="ordersOverTimeChart"></canvas>
                    </div>
                </div>
                <div class="ult_orders_chart_card">
                    <h3 class="ult_orders_chart_title">Répartition par statut</h3>
                    <div class="ult_orders_chart_container">
                        <canvas t-ref="ordersByStatusChart"></canvas>
                    </div>
                </div>
                <div class="ult_orders_chart_card">
                    <h3 class="ult_orders_chart_title">Tendance du chiffre d'affaires (30 derniers jours)</h3>
                    <div class="ult_orders_chart_container">
                        <canvas t-ref="revenueTrendChart"></canvas>
                    </div>
                </div>
                <div class="ult_orders_chart_card">
                    <h3 class="ult_orders_chart_title">Chiffre d'affaires mensuel (12 derniers mois)</h3>
                    <div class="ult_orders_chart_container">
                        <canvas t-ref="monthlyRevenueChart"></canvas>
                    </div>
                </div>
                <div class="ult_orders_chart_card">
                    <h3 class="ult_orders_chart_title">Top produits par chiffre d'affaires</h3>
                    <div class="ult_orders_chart_container">
                        <canvas t-ref="topProductsBySalesChart"></canvas>
                    </div>
                </div>
                <div class="ult_orders_chart_card">
                    <h3 class="ult_orders_chart_title">Top clients par nombre de commandes</h3>
                    <div class="ult_orders_chart_container">
                        <canvas t-ref="topCustomersByOrdersChart"></canvas>
                    </div>
                </div>
            </div>

            <!-- Commandes récentes -->
            <div class="ult_users_section">
                <div class="ult_users_section_header">
                    <h2 class="ult_users_section_title">Commandes récentes</h2>
                </div>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Commande</th>
                                <th>Client</th>
                                <th>Date</th>
                                <th>Montant</th>
                                <th>État</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.recentOrders" t-as="order" t-key="order.id">
                                <tr>
                                    <td t-esc="order.name"/>
                                    <td t-esc="order.customer"/>
                                    <td t-esc="order.date"/>
                                    <td t-esc="DashboardUtils.formatCurrency(order.amount)"/>
                                    <td>
                                        <span class="ult_order_status_badge" t-att-class="'ult_order_status_' + order.state">
                                            <t t-if="order.state === 'draft'">Brouillon</t>
                                            <t t-elif="order.state === 'sent'">Envoyé</t>
                                            <t t-elif="order.state === 'sale'">Confirmé</t>
                                            <t t-elif="order.state === 'done'">Terminé</t>
                                            <t t-elif="order.state === 'cancel'">Annulé</t>
                                            <t t-else="" t-esc="order.state"/>
                                        </span>
                                    </td>
                                    <td>
                                        <button class="btn btn-xs btn-info"
                                                t-on-click="() => this.openOrderForm(order.id)">
                                            Voir
                                        </button>
                                    </td>
                                </tr>
                            </t>
                            <tr t-if="state.recentOrders.length === 0">
                                <td colspan="6" class="ult_users_empty">Aucune commande trouvée</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Meilleurs clients -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Meilleurs clients (par CA)</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Client</th>
                                <th>Nombre de commandes</th>
                                <th>Chiffre d'affaires</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.topCustomers" t-as="cust" t-key="cust.id">
                                <tr>
                                    <td t-esc="cust.name"/>
                                    <td t-esc="DashboardUtils.formatNumber(cust.ordersCount, 0)"/>
                                    <td t-esc="DashboardUtils.formatCurrency(cust.totalAmount)"/>
                                </tr>
                            </t>
                            <tr t-if="state.topCustomers.length === 0">
                                <td colspan="3" class="ult_users_empty">Aucun client trouvé</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <div class="ult_users_dashboard_loading" t-if="state.loading">
            <div class="ult_users_loading_spinner"></div>
            <p>Chargement des données commandes...</p>
        </div>
    </div>
`;


