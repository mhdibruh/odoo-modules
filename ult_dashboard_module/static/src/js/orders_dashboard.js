/** @odoo-module **/

import { Component, onMounted, useState, useRef, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";
import { DashboardControls } from "./dashboard_controls";

export class OrdersDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            dateRange: null,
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
            // New features
            pendingOrders: [],
            overdueOrders: [],
            paymentStatusData: {
                paid: 0,
                unpaid: 0,
                partial: 0,
            },
            salesReps: [],
            searchTerm: '',
            filterStatus: 'all',
            filterPaymentStatus: 'all',
            filterAmountRange: 'all',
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
            await this.loadOrderAnalytics();
            await this.loadSalesReps();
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

    /**
     * Handle date range change
     */
    onDateRangeChange(dateRange) {
        this.state.dateRange = dateRange;
        // Reload data with new date range
        this.loadOrdersData();
    }

    /**
     * Export dashboard data
     */
    async onExport(format) {
        // Export recent orders table
        const exportData = this.state.recentOrders.map(order => ({
            'Order': order.name,
            'Customer': order.customer,
            'Date': order.date,
            'Amount': order.amount,
            'State': order.state,
        }));
        return exportData;
    }

    async loadOrdersAnalytics() {
        try {
            console.log("🔵 Chargement des statistiques commandes...");

            // Build domain with date range if available
            const domain = [];
            if (this.state.dateRange && this.state.dateRange.startDate && this.state.dateRange.endDate) {
                domain.push(['date_order', '>=', this.state.dateRange.startDate]);
                domain.push(['date_order', '<=', this.state.dateRange.endDate + ' 23:59:59']);
            }

            const totalOrders = await this.orm.searchCount("sale.order", domain);
            const quotations = await this.orm.searchCount("sale.order", [...domain, ["state", "in", ["draft", "sent"]]]);
            const confirmedOrders = await this.orm.searchCount("sale.order", [...domain, ["state", "=", "sale"]]);
            const doneOrders = await this.orm.searchCount("sale.order", [...domain, ["state", "=", "done"]]);
            const cancelledOrders = await this.orm.searchCount("sale.order", [...domain, ["state", "=", "cancel"]]);

            // Use sample-based calculation for large datasets
            const totalConfirmed = confirmedOrders + doneOrders;
            const sampleSize = Math.min(100, totalConfirmed); // Sample max 100 orders
            const ordersDomain = [...domain, ["state", "in", ["sale", "done"]]];
            const orders = await this.orm.searchRead(
                "sale.order",
                ordersDomain,
                ["amount_total"],
                { limit: sampleSize, order: "id" } // Order by ID for consistent sampling
            );

            let totalAmount = 0;
            for (const o of orders) {
                totalAmount += o.amount_total || 0;
            }
            // Scale up total if we sampled (for large datasets)
            const scaleFactor = totalConfirmed > sampleSize ? totalConfirmed / sampleSize : 1;
            const estimatedTotalAmount = totalAmount * scaleFactor;
            const avgAmount = orders.length > 0 ? totalAmount / orders.length : 0;

            this.state.ordersAnalytics = {
                totalOrders,
                quotations,
                confirmedOrders,
                doneOrders,
                cancelledOrders,
                totalAmount: estimatedTotalAmount,
                avgAmount,
            };

            console.log("✅ Statistiques commandes chargées :", this.state.ordersAnalytics);
        } catch (error) {
            console.error("❌ Erreur lors du chargement des statistiques commandes :", error);
        }
    }

    async loadRecentOrders() {
        try {
            console.log("🔵 Chargement des commandes récentes...");
            // Build domain with date range if available
            const domain = [];
            if (this.state.dateRange && this.state.dateRange.startDate && this.state.dateRange.endDate) {
                domain.push(['date_order', '>=', this.state.dateRange.startDate]);
                domain.push(['date_order', '<=', this.state.dateRange.endDate + ' 23:59:59']);
            }
            const orders = await this.orm.searchRead(
                "sale.order",
                domain,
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
            // Build domain with date range if available
            const domain = [["state", "in", ["sale", "done"]]];
            if (this.state.dateRange && this.state.dateRange.startDate && this.state.dateRange.endDate) {
                domain.push(['date_order', '>=', this.state.dateRange.startDate]);
                domain.push(['date_order', '<=', this.state.dateRange.endDate + ' 23:59:59']);
            }
            const orders = await this.orm.searchRead(
                "sale.order",
                domain,
                ["partner_id", "amount_total"],
                { limit: 2000 }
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

            console.log("✅ Meilleurs clients chargés :", this.state.topCustomers.length);
        } catch (error) {
            console.error("❌ Erreur lors du chargement des meilleurs clients :", error);
            this.state.topCustomers = [];
        }
    }

    async loadChartData() {
        try {
            console.log("🔵 Chargement des données pour les graphiques...");
            
            // Build domain with date range if available, otherwise use last 30 days
            let ordersDomain = [];
            if (this.state.dateRange && this.state.dateRange.startDate && this.state.dateRange.endDate) {
                ordersDomain = [
                    ['date_order', '>=', this.state.dateRange.startDate],
                    ['date_order', '<=', this.state.dateRange.endDate + ' 23:59:59']
                ];
            } else {
                const thirtyDaysAgo = new Date();
                thirtyDaysAgo.setDate(thirtyDaysAgo.getDate() - 30);
                const dateStr = thirtyDaysAgo.toISOString().split('T')[0];
                ordersDomain = [["date_order", ">=", dateStr]];
            }

            const orders = await this.orm.searchRead(
                "sale.order",
                ordersDomain,
                ["date_order", "amount_total", "state"],
                { limit: 1000 }
            );

            // 1. Orders over time (last 30 days)
            const ordersByDate = {};
            for (const o of orders) {
                if (!o.date_order) continue;
                const date = o.date_order.split(" ")[0];
                if (!ordersByDate[date]) {
                    ordersByDate[date] = 0;
                }
                ordersByDate[date] += 1;
            }
            const sortedDates = Object.keys(ordersByDate).sort();
            this.state.chartData.ordersOverTime = {
                labels: sortedDates,
                data: sortedDates.map(d => ordersByDate[d] || 0),
            };

            // 2. Orders by status
            const statusCounts = {
                draft: 0,
                sent: 0,
                sale: 0,
                done: 0,
                cancel: 0,
            };
            for (const o of orders) {
                const state = o.state || "draft";
                if (statusCounts.hasOwnProperty(state)) {
                    statusCounts[state] += 1;
                }
            }
            this.state.chartData.ordersByStatus = {
                labels: ["Brouillon", "Envoyé", "Confirmé", "Terminé", "Annulé"],
                data: [
                    statusCounts.draft,
                    statusCounts.sent,
                    statusCounts.sale,
                    statusCounts.done,
                    statusCounts.cancel,
                ],
            };

            // 3. Revenue trend (last 30 days)
            const revenueByDate = {};
            for (const o of orders) {
                if (!o.date_order || !o.amount_total) continue;
                const date = o.date_order.split(" ")[0];
                if (!revenueByDate[date]) {
                    revenueByDate[date] = 0;
                }
                if (o.state === "sale" || o.state === "done") {
                    revenueByDate[date] += o.amount_total || 0;
                }
            }
            this.state.chartData.revenueTrend = {
                labels: sortedDates,
                data: sortedDates.map(d => revenueByDate[d] || 0),
            };

            // 4. Monthly revenue (last 12 months)
            const monthlyRevenue = {};
            for (const o of orders) {
                if (!o.date_order || !o.amount_total) continue;
                if (o.state === "sale" || o.state === "done") {
                    const date = new Date(o.date_order);
                    const monthKey = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
                    if (!monthlyRevenue[monthKey]) {
                        monthlyRevenue[monthKey] = 0;
                    }
                    monthlyRevenue[monthKey] += o.amount_total || 0;
                }
            }
            const sortedMonths = Object.keys(monthlyRevenue).sort().slice(-12);
            this.state.chartData.monthlyRevenue = {
                labels: sortedMonths.map(m => {
                    const [year, month] = m.split("-");
                    const monthNames = ["Jan", "Fév", "Mar", "Avr", "Mai", "Jun", "Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"];
                    return `${monthNames[parseInt(month) - 1]} ${year}`;
                }),
                data: sortedMonths.map(m => monthlyRevenue[m] || 0),
            };

            // 5. Top products by sales (from order lines)
            const orderLines = await this.orm.searchRead(
                "sale.order.line",
                [["order_id.state", "in", ["sale", "done"]]],
                ["product_id", "product_uom_qty", "price_subtotal"],
                { limit: 2000 }
            );

            const productSalesMap = {};
            for (const line of orderLines) {
                if (!line.product_id || line.product_id.length < 2) continue;
                const productId = line.product_id[0];
                const productName = line.product_id[1];
                if (!productSalesMap[productId]) {
                    productSalesMap[productId] = {
                        name: productName,
                        revenue: 0,
                        qty: 0,
                    };
                }
                productSalesMap[productId].revenue += line.price_subtotal || 0;
                productSalesMap[productId].qty += line.product_uom_qty || 0;
            }

            const topProducts = Object.values(productSalesMap)
                .sort((a, b) => b.revenue - a.revenue)
                .slice(0, 10);

            this.state.chartData.topProductsBySales = {
                labels: topProducts.map(p => p.name.length > 25 ? p.name.substring(0, 25) + "..." : p.name),
                data: topProducts.map(p => p.revenue),
            };

            // 6. Top customers by order count (use all orders, not just last 30 days)
            const allOrdersForCustomers = await this.orm.searchRead(
                "sale.order",
                [],
                ["partner_id", "state"],
                { limit: 5000 }
            );
            
            const customerOrderMap = {};
            for (const o of allOrdersForCustomers) {
                if (!o.partner_id || o.partner_id.length < 2) continue;
                const partnerId = o.partner_id[0];
                const partnerName = o.partner_id[1];
                if (!customerOrderMap[partnerId]) {
                    customerOrderMap[partnerId] = {
                        name: partnerName,
                        count: 0,
                    };
                }
                customerOrderMap[partnerId].count += 1;
            }

            const topCustomersByCount = Object.values(customerOrderMap)
                .sort((a, b) => b.count - a.count)
                .slice(0, 10);

            this.state.chartData.topCustomersByOrders = {
                labels: topCustomersByCount.map(c => c.name.length > 25 ? c.name.substring(0, 25) + "..." : c.name),
                data: topCustomersByCount.map(c => c.count),
            };

            console.log("✅ Données graphiques chargées");
        } catch (error) {
            console.error("❌ Erreur lors du chargement des données graphiques :", error);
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

    async openAllOrders() {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: "Commandes",
            res_model: "sale.order",
            views: [[false, "tree"], [false, "form"]],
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

    /**
     * Load order analytics (pending, overdue, payment status)
     */
    async loadOrderAnalytics() {
        try {
            // Pending Orders (draft, sent, sale states that need attention)
            const pendingOrders = await this.orm.searchRead(
                "sale.order",
                [["state", "in", ["draft", "sent", "sale"]]],
                ["name", "partner_id", "date_order", "amount_total", "state", "invoice_status"],
                { limit: 10, order: "date_order desc" }
            );

            this.state.pendingOrders = pendingOrders.map(order => ({
                id: order.id,
                name: order.name || "N/A",
                customer: order.partner_id ? order.partner_id[1] : "Unknown",
                date: order.date_order ? new Date(order.date_order).toLocaleDateString() : "N/A",
                amount: order.amount_total || 0,
                state: order.state || "draft",
                invoiceStatus: order.invoice_status || "no",
            }));

            // Overdue Orders (orders that are confirmed but not done after expected date)
            // Calculate expected delivery date (typically 7 days after order date for sale orders)
            const now = new Date();
            const overdueThreshold = new Date(now);
            overdueThreshold.setDate(overdueThreshold.getDate() - 7); // Orders older than 7 days in sale state

            const overdueOrders = await this.orm.searchRead(
                "sale.order",
                [
                    ["state", "=", "sale"],
                    ["date_order", "<", overdueThreshold.toISOString().split('T')[0]]
                ],
                ["name", "partner_id", "date_order", "amount_total", "invoice_status"],
                { limit: 10, order: "date_order asc" }
            );

            this.state.overdueOrders = overdueOrders.map(order => ({
                id: order.id,
                name: order.name || "N/A",
                customer: order.partner_id ? order.partner_id[1] : "Unknown",
                date: order.date_order ? new Date(order.date_order).toLocaleDateString() : "N/A",
                amount: order.amount_total || 0,
                daysOverdue: Math.floor((now - new Date(order.date_order)) / (1000 * 60 * 60 * 24)),
                invoiceStatus: order.invoice_status || "no",
            }));

            // Payment Status Summary
            const allOrders = await this.orm.searchRead(
                "sale.order",
                [["state", "in", ["sale", "done"]]],
                ["invoice_status", "amount_total", "amount_residual"],
                { limit: 1000 }
            );

            let paid = 0, unpaid = 0, partial = 0;
            allOrders.forEach(order => {
                const total = order.amount_total || 0;
                const residual = order.amount_residual || 0;
                
                if (residual === 0 && total > 0) {
                    paid++;
                } else if (residual === total) {
                    unpaid++;
                } else if (residual > 0 && residual < total) {
                    partial++;
                }
            });

            this.state.paymentStatusData = { paid, unpaid, partial };
        } catch (error) {
            console.error("❌ Error loading order analytics:", error);
            this.state.pendingOrders = [];
            this.state.overdueOrders = [];
            this.state.paymentStatusData = { paid: 0, unpaid: 0, partial: 0 };
        }
    }

    /**
     * Load sales representatives performance
     */
    async loadSalesReps() {
        try {
            const orders = await this.orm.searchRead(
                "sale.order",
                [["state", "in", ["sale", "done"]]],
                ["user_id", "amount_total", "date_order"],
                { limit: 500 }
            );

            const repMap = {};
            orders.forEach(order => {
                if (order.user_id && order.user_id.length >= 2) {
                    const repId = order.user_id[0];
                    const repName = order.user_id[1];
                    
                    if (!repMap[repId]) {
                        repMap[repId] = {
                            id: repId,
                            name: repName,
                            ordersCount: 0,
                            totalRevenue: 0,
                        };
                    }
                    
                    repMap[repId].ordersCount++;
                    repMap[repId].totalRevenue += order.amount_total || 0;
                }
            });

            this.state.salesReps = Object.values(repMap)
                .sort((a, b) => b.totalRevenue - a.totalRevenue)
                .slice(0, 10);
        } catch (error) {
            console.error("❌ Error loading sales reps:", error);
            this.state.salesReps = [];
        }
    }

    /**
     * Filter orders based on search and filters
     */
    get filteredRecentOrders() {
        let filtered = [...this.state.recentOrders];
        
        // Search filter
        if (this.state.searchTerm) {
            const term = this.state.searchTerm.toLowerCase();
            filtered = filtered.filter(order => 
                order.name.toLowerCase().includes(term) ||
                order.customer.toLowerCase().includes(term)
            );
        }
        
        // Status filter
        if (this.state.filterStatus !== 'all') {
            filtered = filtered.filter(order => order.state === this.state.filterStatus);
        }
        
        // Payment status filter
        if (this.state.filterPaymentStatus !== 'all') {
            filtered = filtered.filter(order => {
                // This would need invoice_status field in recentOrders
                // For now, we'll skip this filter if data is not available
                return true;
            });
        }
        
        // Amount range filter
        if (this.state.filterAmountRange !== 'all') {
            filtered = filtered.filter(order => {
                const amount = order.amount || 0;
                if (this.state.filterAmountRange === '0-100') return amount >= 0 && amount < 100;
                if (this.state.filterAmountRange === '100-500') return amount >= 100 && amount < 500;
                if (this.state.filterAmountRange === '500-1000') return amount >= 500 && amount < 1000;
                if (this.state.filterAmountRange === '1000+') return amount >= 1000;
                return true;
            });
        }
        
        return filtered;
    }

    /**
     * Handle search input
     */
    onSearchInput(ev) {
        this.state.searchTerm = ev.target.value;
    }

    /**
     * Handle filter changes
     */
    onFilterChange(filterType, value) {
        if (filterType === 'status') {
            this.state.filterStatus = value;
        } else if (filterType === 'paymentStatus') {
            this.state.filterPaymentStatus = value;
        } else if (filterType === 'amountRange') {
            this.state.filterAmountRange = value;
        }
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

OrdersDashboard.components = { DashboardControls };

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

        <!-- Dashboard Controls (Date Filter, Export, Theme) -->
        <DashboardControls 
            onDateRangeChange="(dateRange) => this.onDateRangeChange(dateRange)"
            onExport="(format) => this.onExport(format)"
            exportFilename="orders_dashboard"/>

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

            <!-- Order Analytics: Pending, Overdue, Payment Status -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Order Analytics</h2>
                <div class="ult_users_analytics_grid" style="grid-template-columns: repeat(4, 1fr);">
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon active">
                            <i class="fa fa-clock"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Pending Orders</div>
                            <div class="ult_users_analytics_value" t-esc="state.pendingOrders.length"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon inactive">
                            <i class="fa fa-exclamation-triangle"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Overdue Orders</div>
                            <div class="ult_users_analytics_value" t-esc="state.overdueOrders.length"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon admin">
                            <i class="fa fa-check-circle"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Paid Orders</div>
                            <div class="ult_users_analytics_value" t-esc="state.paymentStatusData.paid"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon portal">
                            <i class="fa fa-exclamation-circle"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Unpaid Orders</div>
                            <div class="ult_users_analytics_value" t-esc="state.paymentStatusData.unpaid"/>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Pending Orders -->
            <div class="ult_users_section" t-if="state.pendingOrders.length > 0">
                <h2 class="ult_users_section_title">Pending Orders (Need Attention)</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Order</th>
                                <th>Customer</th>
                                <th>Date</th>
                                <th>Amount</th>
                                <th>Status</th>
                                <th>Invoice Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.pendingOrders" t-as="order" t-key="order.id">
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
                                            <t t-else="" t-esc="order.state"/>
                                        </span>
                                    </td>
                                    <td t-esc="order.invoiceStatus"/>
                                    <td>
                                        <button class="btn btn-xs btn-info" t-on-click="() => this.openOrderForm(order.id)">
                                            <i class="fa fa-eye"></i> View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Overdue Orders -->
            <div class="ult_users_section" t-if="state.overdueOrders.length > 0">
                <h2 class="ult_users_section_title">Overdue Orders</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Order</th>
                                <th>Customer</th>
                                <th>Date</th>
                                <th>Days Overdue</th>
                                <th>Amount</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.overdueOrders" t-as="order" t-key="order.id">
                                <tr class="ult_failed_login_row">
                                    <td t-esc="order.name"/>
                                    <td t-esc="order.customer"/>
                                    <td t-esc="order.date"/>
                                    <td>
                                        <span class="ult_order_status_badge ult_order_status_cancel" t-esc="order.daysOverdue + ' days'"/>
                                    </td>
                                    <td t-esc="DashboardUtils.formatCurrency(order.amount)"/>
                                    <td>
                                        <button class="btn btn-xs btn-info" t-on-click="() => this.openOrderForm(order.id)">
                                            <i class="fa fa-eye"></i> View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Sales Rep Performance -->
            <div class="ult_users_section" t-if="state.salesReps.length > 0">
                <h2 class="ult_users_section_title">Sales Representative Performance</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Rank</th>
                                <th>Sales Rep</th>
                                <th>Orders Count</th>
                                <th>Total Revenue</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.salesReps" t-as="rep" t-key="rep.id">
                                <tr>
                                    <td><span class="ult_rank_badge" t-esc="state.salesReps.indexOf(rep) + 1"/></td>
                                    <td t-esc="rep.name"/>
                                    <td t-esc="DashboardUtils.formatNumber(rep.ordersCount, 0)"/>
                                    <td t-esc="DashboardUtils.formatCurrency(rep.totalRevenue)"/>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Commandes récentes -->
            <div class="ult_users_section">
                <div class="ult_users_section_header">
                    <h2 class="ult_users_section_title">Commandes récentes</h2>
                    <div class="ult_users_section_actions">
                        <button class="btn btn-sm btn-primary" t-on-click="openAllOrders">
                            <i class="fa fa-list"></i> Voir tout
                        </button>
                    </div>
                </div>
                
                <!-- Advanced Filters -->
                <div class="ult_users_filters">
                    <div class="ult_filter_group">
                        <label>Search:</label>
                        <input type="text" 
                               class="form-control ult_search_input" 
                               placeholder="Search by order number or customer..."
                               t-att-value="state.searchTerm"
                               t-on-input="(ev) => this.onSearchInput(ev)"/>
                    </div>
                    <div class="ult_filter_group">
                        <label>Status:</label>
                        <select class="form-control ult_filter_select" 
                                t-att-value="state.filterStatus"
                                t-on-change="(ev) => this.onFilterChange('status', ev.target.value)">
                            <option value="all">All Statuses</option>
                            <option value="draft">Draft</option>
                            <option value="sent">Sent</option>
                            <option value="sale">Confirmed</option>
                            <option value="done">Done</option>
                            <option value="cancel">Cancelled</option>
                        </select>
                    </div>
                    <div class="ult_filter_group">
                        <label>Payment Status:</label>
                        <select class="form-control ult_filter_select" 
                                t-att-value="state.filterPaymentStatus"
                                t-on-change="(ev) => this.onFilterChange('paymentStatus', ev.target.value)">
                            <option value="all">All</option>
                            <option value="paid">Paid</option>
                            <option value="unpaid">Unpaid</option>
                            <option value="partial">Partial</option>
                        </select>
                    </div>
                    <div class="ult_filter_group">
                        <label>Amount Range:</label>
                        <select class="form-control ult_filter_select" 
                                t-att-value="state.filterAmountRange"
                                t-on-change="(ev) => this.onFilterChange('amountRange', ev.target.value)">
                            <option value="all">All Amounts</option>
                            <option value="0-100">0 - 100</option>
                            <option value="100-500">100 - 500</option>
                            <option value="500-1000">500 - 1000</option>
                            <option value="1000+">1000+</option>
                        </select>
                    </div>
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
                            <t t-foreach="filteredRecentOrders" t-as="order" t-key="order.id">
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
                            <tr t-if="filteredRecentOrders.length === 0">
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


