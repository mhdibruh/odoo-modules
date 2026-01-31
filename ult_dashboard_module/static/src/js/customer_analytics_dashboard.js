/** @odoo-module **/

import { Component, onMounted, useState, useRef, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

/**
 * Customer Analytics Dashboard Component
 * Displays CLV, segmentation, retention metrics, and customer insights
 */
export class CustomerAnalyticsDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.rpc = useService("rpc");
        this.state = useState({
            loading: true,
            // CLV Metrics
            clvMetrics: {
                averageCLV: 0,
                totalCLV: 0,
                topCLVCustomers: [],
            },
            // Segmentation
            segmentation: {
                vip: { count: 0, revenue: 0, percentage: 0 },
                regular: { count: 0, revenue: 0, percentage: 0 },
                new: { count: 0, revenue: 0, percentage: 0 },
                atRisk: { count: 0, revenue: 0, percentage: 0 },
            },
            // Retention Metrics
            retention: {
                churnRate: 0,
                repeatPurchaseRate: 0,
                averageOrdersPerCustomer: 0,
                retentionByCohort: [],
            },
            // Acquisition Trends
            acquisitionTrends: [],
            // Top Customers
            topCustomers: [],
            // Customer Cohorts
            cohorts: [],
        });
        
        this.clvChartRef = useRef("clvChart");
        this.retentionChartRef = useRef("retentionChart");
        this.acquisitionChartRef = useRef("acquisitionChart");
        this.cohortChartRef = useRef("cohortChart");
        
        this.clvChart = null;
        this.retentionChart = null;
        this.acquisitionChart = null;
        this.cohortChart = null;

        onMounted(async () => {
            await this.loadAllData();
            // Delay chart rendering to ensure Chart.js is loaded
            setTimeout(() => {
                this.renderCharts();
            }, 500);
        });
    }

    async loadAllData() {
        this.state.loading = true;
        try {
            const data = await this.rpc("/dashboard/get_customer_analytics", {});
            
            if (data.success) {
                this.state.clvMetrics = data.clv_metrics || this.state.clvMetrics;
                this.state.segmentation = data.segmentation || this.state.segmentation;
                this.state.retention = data.retention || this.state.retention;
                this.state.acquisitionTrends = data.acquisition_trends || [];
                this.state.topCustomers = data.top_customers || [];
                this.state.cohorts = data.cohorts || [];
            }
        } catch (error) {
            console.error("Error loading customer analytics:", error);
        } finally {
            this.state.loading = false;
        }
    }

    renderCharts() {
        // Lazy load Chart.js
        if (typeof window.Chart === 'undefined') {
            setTimeout(() => this.renderCharts(), 100);
            return;
        }

        // CLV Distribution Chart
        if (this.clvChartRef.el && this.state.clvMetrics.topCLVCustomers.length > 0) {
            const ctx = this.clvChartRef.el.getContext('2d');
            if (this.clvChart) this.clvChart.destroy();
            
            this.clvChart = new window.Chart(ctx, {
                type: 'bar',
                data: {
                    labels: this.state.clvMetrics.topCLVCustomers.slice(0, 10).map(c => 
                        c.name.length > 20 ? c.name.substring(0, 20) + "..." : c.name
                    ),
                    datasets: [{
                        label: 'CLV',
                        data: this.state.clvMetrics.topCLVCustomers.slice(0, 10).map(c => c.clv),
                        backgroundColor: 'rgba(102, 126, 234, 0.8)',
                        borderColor: 'rgba(102, 126, 234, 1)',
                        borderWidth: 1
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        title: { display: true, text: 'Top 10 Customers by CLV' }
                    },
                    scales: {
                        y: { beginAtZero: true }
                    }
                }
            });
        }

        // Retention Chart
        if (this.retentionChartRef.el && this.state.retention.retentionByCohort.length > 0) {
            const ctx = this.retentionChartRef.el.getContext('2d');
            if (this.retentionChart) this.retentionChart.destroy();
            
            this.retentionChart = new window.Chart(ctx, {
                type: 'line',
                data: {
                    labels: this.state.retention.retentionByCohort.map(c => c.cohort),
                    datasets: [{
                        label: 'Retention Rate %',
                        data: this.state.retention.retentionByCohort.map(c => c.rate),
                        borderColor: 'rgba(40, 167, 69, 1)',
                        backgroundColor: 'rgba(40, 167, 69, 0.1)',
                        tension: 0.4,
                        fill: true
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true },
                        title: { display: true, text: 'Customer Retention by Cohort' }
                    },
                    scales: {
                        y: { beginAtZero: true, max: 100 }
                    }
                }
            });
        }

        // Acquisition Trends Chart
        if (this.acquisitionChartRef.el && this.state.acquisitionTrends.length > 0) {
            const ctx = this.acquisitionChartRef.el.getContext('2d');
            if (this.acquisitionChart) this.acquisitionChart.destroy();
            
            this.acquisitionChart = new window.Chart(ctx, {
                type: 'bar',
                data: {
                    labels: this.state.acquisitionTrends.map(t => t.period),
                    datasets: [{
                        label: 'New Customers',
                        data: this.state.acquisitionTrends.map(t => t.count),
                        backgroundColor: 'rgba(23, 162, 184, 0.8)',
                        borderColor: 'rgba(23, 162, 184, 1)',
                        borderWidth: 1
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        title: { display: true, text: 'Customer Acquisition Trends' }
                    },
                    scales: {
                        y: { beginAtZero: true }
                    }
                }
            });
        }
    }

    getSegmentClass(segment) {
        const classes = {
            vip: 'ult_segment_vip',
            regular: 'ult_segment_regular',
            new: 'ult_segment_new',
            atRisk: 'ult_segment_at_risk',
        };
        return classes[segment] || '';
    }

    getSegmentIcon(segment) {
        const icons = {
            vip: 'fa-star',
            regular: 'fa-user',
            new: 'fa-user-plus',
            atRisk: 'fa-exclamation-triangle',
        };
        return icons[segment] || 'fa-user';
    }

    async openCustomer(customerId) {
        try {
            await this.action.doAction({
                type: 'ir.actions.act_window',
                name: 'Customer',
                res_model: 'res.partner',
                res_id: customerId,
                views: [[false, 'form']],
                target: 'current',
            });
        } catch (error) {
            console.error("Error opening customer:", error);
        }
    }

    async openAllCustomers() {
        try {
            await this.action.doAction({
                type: 'ir.actions.act_window',
                name: 'Customers',
                res_model: 'res.partner',
                views: [[false, 'tree'], [false, 'form']],
                target: 'current',
                domain: [['customer_rank', '>', 0]],
            });
        } catch (error) {
            console.error("Error opening customers:", error);
        }
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

CustomerAnalyticsDashboard.template = xml`
    <div class="ult_customer_analytics_dashboard">
        <div class="ult_dashboard_page_header">
            <h1><i class="fa fa-users"></i> Customer Analytics</h1>
            <button class="btn btn-primary" t-on-click="openAllCustomers">
                <i class="fa fa-list"></i> View All Customers
            </button>
        </div>

        <div class="ult_customer_analytics_content" t-if="!state.loading">
            <!-- CLV Metrics KPIs -->
            <div class="ult_customer_kpis">
                <div class="ult_customer_kpi_card ult_customer_kpi_primary">
                    <div class="ult_customer_kpi_icon"><i class="fa fa-dollar-sign"></i></div>
                    <div class="ult_customer_kpi_content">
                        <div class="ult_customer_kpi_label">Average CLV</div>
                        <div class="ult_customer_kpi_value" t-esc="this.DashboardUtils.formatCurrency(state.clvMetrics.averageCLV)"/>
                    </div>
                </div>
                <div class="ult_customer_kpi_card">
                    <div class="ult_customer_kpi_icon"><i class="fa fa-chart-line"></i></div>
                    <div class="ult_customer_kpi_content">
                        <div class="ult_customer_kpi_label">Total CLV</div>
                        <div class="ult_customer_kpi_value" t-esc="this.DashboardUtils.formatCurrency(state.clvMetrics.totalCLV)"/>
                    </div>
                </div>
                <div class="ult_customer_kpi_card ult_customer_kpi_success">
                    <div class="ult_customer_kpi_icon"><i class="fa fa-sync"></i></div>
                    <div class="ult_customer_kpi_content">
                        <div class="ult_customer_kpi_label">Repeat Purchase Rate</div>
                        <div class="ult_customer_kpi_value" t-esc="this.DashboardUtils.formatNumber(state.retention.repeatPurchaseRate, 1) + '%'"/>
                    </div>
                </div>
                <div class="ult_customer_kpi_card ult_customer_kpi_warning">
                    <div class="ult_customer_kpi_icon"><i class="fa fa-exclamation-circle"></i></div>
                    <div class="ult_customer_kpi_content">
                        <div class="ult_customer_kpi_label">Churn Rate</div>
                        <div class="ult_customer_kpi_value" t-esc="this.DashboardUtils.formatNumber(state.retention.churnRate, 1) + '%'"/>
                    </div>
                </div>
                <div class="ult_customer_kpi_card">
                    <div class="ult_customer_kpi_icon"><i class="fa fa-shopping-cart"></i></div>
                    <div class="ult_customer_kpi_content">
                        <div class="ult_customer_kpi_label">Avg Orders/Customer</div>
                        <div class="ult_customer_kpi_value" t-esc="this.DashboardUtils.formatNumber(state.retention.averageOrdersPerCustomer, 1)"/>
                    </div>
                </div>
            </div>

            <!-- Customer Segmentation -->
            <div class="ult_customer_section">
                <div class="ult_customer_section_header">
                    <h2><i class="fa fa-layer-group"></i> Customer Segmentation</h2>
                </div>
                <div class="ult_segmentation_grid">
                    <div class="ult_segment_card" t-att-class="'ult_segment_vip'">
                        <div class="ult_segment_header">
                            <i class="fa fa-star"></i>
                            <h3>VIP Customers</h3>
                        </div>
                        <div class="ult_segment_body">
                            <div class="ult_segment_count" t-esc="state.segmentation.vip.count"/>
                            <div class="ult_segment_revenue" t-esc="this.DashboardUtils.formatCurrency(state.segmentation.vip.revenue)"/>
                            <div class="ult_segment_percentage" t-esc="this.DashboardUtils.formatNumber(state.segmentation.vip.percentage, 1) + '%'"/>
                        </div>
                    </div>
                    <div class="ult_segment_card" t-att-class="'ult_segment_regular'">
                        <div class="ult_segment_header">
                            <i class="fa fa-user"></i>
                            <h3>Regular Customers</h3>
                        </div>
                        <div class="ult_segment_body">
                            <div class="ult_segment_count" t-esc="state.segmentation.regular.count"/>
                            <div class="ult_segment_revenue" t-esc="this.DashboardUtils.formatCurrency(state.segmentation.regular.revenue)"/>
                            <div class="ult_segment_percentage" t-esc="this.DashboardUtils.formatNumber(state.segmentation.regular.percentage, 1) + '%'"/>
                        </div>
                    </div>
                    <div class="ult_segment_card" t-att-class="'ult_segment_new'">
                        <div class="ult_segment_header">
                            <i class="fa fa-user-plus"></i>
                            <h3>New Customers</h3>
                        </div>
                        <div class="ult_segment_body">
                            <div class="ult_segment_count" t-esc="state.segmentation.new.count"/>
                            <div class="ult_segment_revenue" t-esc="this.DashboardUtils.formatCurrency(state.segmentation.new.revenue)"/>
                            <div class="ult_segment_percentage" t-esc="this.DashboardUtils.formatNumber(state.segmentation.new.percentage, 1) + '%'"/>
                        </div>
                    </div>
                    <div class="ult_segment_card" t-att-class="'ult_segment_at_risk'">
                        <div class="ult_segment_header">
                            <i class="fa fa-exclamation-triangle"></i>
                            <h3>At-Risk Customers</h3>
                        </div>
                        <div class="ult_segment_body">
                            <div class="ult_segment_count" t-esc="state.segmentation.atRisk.count"/>
                            <div class="ult_segment_revenue" t-esc="this.DashboardUtils.formatCurrency(state.segmentation.atRisk.revenue)"/>
                            <div class="ult_segment_percentage" t-esc="this.DashboardUtils.formatNumber(state.segmentation.atRisk.percentage, 1) + '%'"/>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Charts Row -->
            <div class="ult_customer_charts_row">
                <div class="ult_customer_chart_card">
                    <div class="ult_customer_chart_header">
                        <h3>Top Customers by CLV</h3>
                    </div>
                    <div class="ult_customer_chart_body">
                        <canvas t-ref="clvChart" style="max-height: 300px;"></canvas>
                    </div>
                </div>
                <div class="ult_customer_chart_card">
                    <div class="ult_customer_chart_header">
                        <h3>Retention by Cohort</h3>
                    </div>
                    <div class="ult_customer_chart_body">
                        <canvas t-ref="retentionChart" style="max-height: 300px;"></canvas>
                    </div>
                </div>
            </div>

            <div class="ult_customer_charts_row">
                <div class="ult_customer_chart_card">
                    <div class="ult_customer_chart_header">
                        <h3>Customer Acquisition Trends</h3>
                    </div>
                    <div class="ult_customer_chart_body">
                        <canvas t-ref="acquisitionChart" style="max-height: 300px;"></canvas>
                    </div>
                </div>
            </div>

            <!-- Top Customers Table -->
            <div class="ult_customer_section">
                <div class="ult_customer_section_header">
                    <h2><i class="fa fa-trophy"></i> Top Customers by CLV</h2>
                </div>
                <div class="ult_customer_table_container" t-if="state.topCustomers.length > 0">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Customer</th>
                                <th>CLV</th>
                                <th>Total Orders</th>
                                <th>Total Revenue</th>
                                <th>Avg Order Value</th>
                                <th>Last Order</th>
                                <th>Segment</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.topCustomers" t-as="customer" t-key="customer.id">
                                <tr>
                                    <td t-esc="customer.name"/>
                                    <td class="ult_text_primary" t-esc="this.DashboardUtils.formatCurrency(customer.clv)"/>
                                    <td t-esc="customer.orders_count"/>
                                    <td t-esc="this.DashboardUtils.formatCurrency(customer.total_revenue)"/>
                                    <td t-esc="this.DashboardUtils.formatCurrency(customer.avg_order_value)"/>
                                    <td t-esc="customer.last_order_date || 'N/A'"/>
                                    <td>
                                        <span class="ult_segment_badge" t-att-class="'ult_segment_badge_' + customer.segment">
                                            <t t-esc="customer.segment.toUpperCase()"/>
                                        </span>
                                    </td>
                                    <td>
                                        <button class="btn btn-xs btn-link" t-on-click="() => this.openCustomer(customer.id)">
                                            View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
                <div class="ult_dashboard_empty" t-if="state.topCustomers.length === 0">
                    No customer data available
                </div>
            </div>
        </div>

        <div class="ult_dashboard_loading" t-if="state.loading">
            Loading customer analytics...
        </div>
    </div>
`;

CustomerAnalyticsDashboard.components = {};
CustomerAnalyticsDashboard.props = {};

