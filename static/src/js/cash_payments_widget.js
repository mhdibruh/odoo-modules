/** @odoo-module **/

import { Component, onMounted, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

/**
 * Cash & Payments Widget
 * Shows cash in POS, differences, payment methods, and pending invoices
 */
export class CashPaymentsWidget extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            cashData: null,
            paymentMethods: [],
            pendingInvoices: [],
            alerts: [],
        });

        onMounted(() => {
            this.loadCashData();
        });
    }

    async loadCashData() {
        this.state.loading = true;
        try {
            const result = await this.rpc("/dashboard/get_cash_payments_data");
            if (result.success) {
                this.state.cashData = result.data.cash_data || {};
                this.state.paymentMethods = result.data.payment_methods || [];
                this.state.pendingInvoices = result.data.pending_invoices || [];
                this.state.alerts = result.data.alerts || [];
            } else {
                console.error("Error loading cash & payments data:", result.error);
            }
        } catch (error) {
            console.error("RPC Error loading cash & payments data:", error);
        } finally {
            this.state.loading = false;
        }
    }

    async openPosSession(sessionId) {
        await this.action.doAction({
            type: 'ir.actions.act_window',
            res_model: 'pos.session',
            res_id: sessionId,
            views: [[false, 'form']],
            target: 'current',
        });
    }

    async validateInvoice(invoiceId) {
        if (confirm("Are you sure you want to validate this invoice?")) {
            try {
                const result = await this.rpc("/dashboard/cash_action", {
                    action_type: 'validate_invoice',
                    invoice_id: invoiceId,
                });
                if (result.success) {
                    this.loadCashData(); // Refresh
                } else {
                    console.error("Error validating invoice:", result.error);
                }
            } catch (error) {
                console.error("RPC Error validating invoice:", error);
            }
        }
    }

    async lockPos(sessionId) {
        if (confirm("Are you sure you want to lock this POS session?")) {
            try {
                const result = await this.rpc("/dashboard/cash_action", {
                    action_type: 'lock_pos',
                    session_id: sessionId,
                });
                if (result.success) {
                    this.loadCashData(); // Refresh
                } else {
                    console.error("Error locking POS:", result.error);
                }
            } catch (error) {
                console.error("RPC Error locking POS:", error);
            }
        }
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

CashPaymentsWidget.template = xml`
    <div class="ult_cash_payments_widget">
        <div class="ult_widget_header">
            <h2>Cash &amp; Payments</h2>
            <button class="btn btn-sm btn-info" t-on-click="loadCashData">
                Refresh
            </button>
        </div>

        <div class="ult_cash_content" t-if="!state.loading and state.cashData">
            <!-- Cash Summary -->
            <div class="ult_cash_summary_grid">
                <div class="ult_kpi_card">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Total Cash in POS</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value" t-esc="this.DashboardUtils.formatCurrency(state.cashData.total_cash || 0)"/>
                        <div class="ult_kpi_sub_value" t-esc="state.cashData.active_sessions || 0 + ' Active Sessions'"/>
                    </div>
                </div>

                <div class="ult_kpi_card" t-att-class="(state.cashData.cash_difference || 0) > 0 ? 'ult_kpi_warning' : ''">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Cash Difference</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value" t-esc="this.DashboardUtils.formatCurrency(state.cashData.cash_difference || 0)"/>
                        <div class="ult_kpi_sub_value" t-esc="state.cashData.sessions_with_diff || 0 + ' Sessions'"/>
                    </div>
                </div>

                <div class="ult_kpi_card">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Pending Invoices</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value" t-esc="this.DashboardUtils.formatCurrency(state.cashData.pending_amount || 0)"/>
                        <div class="ult_kpi_sub_value" t-esc="state.pendingInvoices.length + ' Invoices'"/>
                    </div>
                </div>
            </div>

            <!-- Alerts -->
            <div class="ult_cash_section" t-if="state.alerts.length > 0">
                <h3>Alerts</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Type</th>
                                <th>Session</th>
                                <th>Message</th>
                                <th>Amount</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.alerts" t-as="alert" t-key="alert.id">
                                <tr t-att-class="alert.severity === 'critical' ? 'text-danger' : 'text-warning'">
                                    <td t-esc="alert.alert_type || 'N/A'"/>
                                    <td t-esc="alert.session_name || 'N/A'"/>
                                    <td t-esc="alert.message || 'N/A'"/>
                                    <td t-esc="this.DashboardUtils.formatCurrency(alert.amount || 0)"/>
                                    <td>
                                        <button type="button" class="btn btn-xs btn-link" 
                                                t-if="alert.session_id"
                                                t-on-click="(ev) => { ev.preventDefault(); ev.stopPropagation(); this.openPosSession(alert.session_id); }">
                                            View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Payment Methods Distribution -->
            <div class="ult_cash_section" t-if="state.paymentMethods.length > 0">
                <h3>Payment Methods Distribution</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Payment Method</th>
                                <th>Amount</th>
                                <th>Count</th>
                                <th>Percentage</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.paymentMethods" t-as="method" t-key="method.id">
                                <tr>
                                    <td t-esc="method.name || 'N/A'"/>
                                    <td t-esc="this.DashboardUtils.formatCurrency(method.amount || 0)"/>
                                    <td t-esc="method.count || 0"/>
                                    <td t-esc="DashboardUtils.formatNumber(method.percentage || 0, 2) + '%'"/>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Pending Invoices -->
            <div class="ult_cash_section" t-if="state.pendingInvoices.length > 0">
                <h3>Pending Invoices</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Invoice</th>
                                <th>Customer</th>
                                <th>Date</th>
                                <th>Amount</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.pendingInvoices" t-as="invoice" t-key="invoice.id">
                                <tr>
                                    <td t-esc="invoice.name || 'N/A'"/>
                                    <td t-esc="invoice.partner_name || 'N/A'"/>
                                    <td t-esc="invoice.date || 'N/A'"/>
                                    <td t-esc="this.DashboardUtils.formatCurrency(invoice.amount || 0)"/>
                                    <td>
                                        <button type="button" class="btn btn-xs btn-link" 
                                                t-on-click="(ev) => { ev.preventDefault(); ev.stopPropagation(); this.validateInvoice(invoice.id); }">
                                            Validate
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
            Loading cash &amp; payments data...
        </div>

        <!-- Empty State -->
        <div class="ult_dashboard_empty" t-if="!state.loading and !state.cashData">
            No cash &amp; payments data available
        </div>
    </div>
`;

CashPaymentsWidget.components = {};
CashPaymentsWidget.props = {};

