/** @odoo-module **/

import { Component, onMounted, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

/**
 * Margins KPI Widget
 * Shows real margin, per category, top profitable, and loss-making products
 */
export class MarginsKPIWidget extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            period: 'today', // today, week, month
            marginData: null,
            categoryData: [],
            topProfitable: [],
            lossMaking: [],
        });

        onMounted(() => {
            this.loadMargins();
        });
    }

    async loadMargins() {
        this.state.loading = true;
        try {
            const result = await this.rpc("/dashboard/get_margin_kpis", {
                period: this.state.period,
            });
            if (result.success) {
                this.state.marginData = result.data;
                this.state.categoryData = result.data.category_margins || [];
                this.state.topProfitable = result.data.top_profitable || [];
                this.state.lossMaking = result.data.loss_making || [];
            } else {
                console.error("Error loading margin KPIs:", result.error);
            }
        } catch (error) {
            console.error("RPC Error loading margin KPIs:", error);
        } finally {
            this.state.loading = false;
        }
    }

    changePeriod(period) {
        this.state.period = period;
        this.loadMargins();
    }

    async viewProduct(productId) {
        await this.action.doAction({
            type: 'ir.actions.act_window',
            res_model: 'product.product',
            res_id: productId,
            views: [[false, 'form']],
            target: 'current',
        });
    }

    async viewCategory(categoryId) {
        await this.action.doAction({
            type: 'ir.actions.act_window',
            res_model: 'product.category',
            res_id: categoryId,
            views: [[false, 'form']],
            target: 'current',
        });
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

MarginsKPIWidget.template = xml`
    <div class="ult_margins_kpi_widget">
        <div class="ult_widget_header">
            <h2>Margins Dashboard</h2>
            <div class="ult_widget_controls">
                <div class="btn-group" role="group">
                    <button type="button" 
                            class="btn btn-sm" 
                            t-att-class="state.period === 'today' ? 'btn-primary' : 'btn-secondary'"
                            t-on-click="() => this.changePeriod('today')">
                        Today
                    </button>
                    <button type="button" 
                            class="btn btn-sm" 
                            t-att-class="state.period === 'week' ? 'btn-primary' : 'btn-secondary'"
                            t-on-click="() => this.changePeriod('week')">
                        Week
                    </button>
                    <button type="button" 
                            class="btn btn-sm" 
                            t-att-class="state.period === 'month' ? 'btn-primary' : 'btn-secondary'"
                            t-on-click="() => this.changePeriod('month')">
                        Month
                    </button>
                </div>
                <button class="btn btn-sm btn-info" t-on-click="loadMargins">
                    Refresh
                </button>
            </div>
        </div>

        <div class="ult_margins_content" t-if="!state.loading and state.marginData">
            <!-- Overall Margins -->
            <div class="ult_margin_summary_grid">
                <div class="ult_kpi_card">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Total Sales</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value" t-esc="DashboardUtils.formatCurrency(state.marginData.total_sales || 0)"/>
                    </div>
                </div>

                <div class="ult_kpi_card">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Total Cost</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value" t-esc="DashboardUtils.formatCurrency(state.marginData.total_cost || 0)"/>
                    </div>
                </div>

                <div class="ult_kpi_card ult_kpi_primary">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Total Margin</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value" t-esc="DashboardUtils.formatCurrency(state.marginData.total_margin || 0)"/>
                        <div class="ult_kpi_sub_value" t-esc="DashboardUtils.formatNumber(state.marginData.margin_percent || 0, 2) + '%'"/>
                    </div>
                </div>
            </div>

            <!-- Margins by Category -->
            <div class="ult_margin_section" t-if="state.categoryData.length > 0">
                <h3>Margins by Category</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Category</th>
                                <th>Sales</th>
                                <th>Cost</th>
                                <th>Margin</th>
                                <th>Margin %</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.categoryData" t-as="cat" t-key="cat.category_id">
                                <tr>
                                    <td t-esc="cat.category_name || 'N/A'"/>
                                    <td t-esc="DashboardUtils.formatCurrency(cat.sales_amount || 0)"/>
                                    <td t-esc="DashboardUtils.formatCurrency(cat.cost_amount || 0)"/>
                                    <td t-att-class="(cat.margin_amount || 0) >= 0 ? 'text-success' : 'text-danger'"
                                        t-esc="DashboardUtils.formatCurrency(cat.margin_amount || 0)"/>
                                    <td t-att-class="(cat.margin_percent || 0) >= 0 ? 'text-success' : 'text-danger'"
                                        t-esc="DashboardUtils.formatNumber(cat.margin_percent || 0, 2) + '%'"/>
                                    <td>
                                        <button class="btn btn-xs btn-link" 
                                                t-if="cat.category_id"
                                                t-on-click="() => this.viewCategory(cat.category_id)">
                                            View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Top Profitable Products -->
            <div class="ult_margin_section" t-if="state.topProfitable.length > 0">
                <h3>Top Profitable Products</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Product</th>
                                <th>Sales</th>
                                <th>Margin</th>
                                <th>Margin %</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.topProfitable" t-as="product" t-key="product.product_id">
                                <tr>
                                    <td t-esc="product.product_name || 'N/A'"/>
                                    <td t-esc="DashboardUtils.formatCurrency(product.sales_amount || 0)"/>
                                    <td class="text-success" t-esc="DashboardUtils.formatCurrency(product.margin_amount || 0)"/>
                                    <td class="text-success" t-esc="DashboardUtils.formatNumber(((product.margin_amount || 0) / (product.sales_amount || 1)) * 100, 2) + '%'"/>
                                    <td>
                                        <button class="btn btn-xs btn-link" 
                                                t-if="product.product_id"
                                                t-on-click="() => this.viewProduct(product.product_id)">
                                            View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Loss-Making Products -->
            <div class="ult_margin_section" t-if="state.lossMaking.length > 0">
                <h3>Loss-Making Products</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Product</th>
                                <th>Sales</th>
                                <th>Margin</th>
                                <th>Margin %</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.lossMaking" t-as="product" t-key="product.product_id">
                                <tr>
                                    <td t-esc="product.product_name || 'N/A'"/>
                                    <td t-esc="DashboardUtils.formatCurrency(product.sales_amount || 0)"/>
                                    <td class="text-danger" t-esc="DashboardUtils.formatCurrency(product.margin_amount || 0)"/>
                                    <td class="text-danger" t-esc="DashboardUtils.formatNumber(((product.margin_amount || 0) / (product.sales_amount || 1)) * 100, 2) + '%'"/>
                                    <td>
                                        <button class="btn btn-xs btn-link" 
                                                t-if="product.product_id"
                                                t-on-click="() => this.viewProduct(product.product_id)">
                                            View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <!-- Loading State -->
        <div class="ult_loading" t-if="state.loading">
            Loading margins...
        </div>

        <!-- Empty State -->
        <div class="ult_dashboard_empty" t-if="!state.loading and !state.marginData">
            No margin data available
        </div>
    </div>
`;

MarginsKPIWidget.components = {};
MarginsKPIWidget.props = {};

