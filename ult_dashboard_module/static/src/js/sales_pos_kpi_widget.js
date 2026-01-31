/** @odoo-module **/

import { Component, onMounted, onWillUnmount, onWillUpdateProps, useState, useRef, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

/**
 * Real-time Sales & POS KPI Widget
 * Shows today's sales, POS vs backend, alerts, and actions
 */
export class SalesPosKPIWidget extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            kpiData: null,
            alerts: [],
            autoRefresh: false, // Disabled by default for better performance
            refreshInterval: 60000, // 60 seconds if enabled
        });
        this.refreshTimer = null;
        
        onMounted(() => {
            console.log("🔵 SalesPosKPIWidget mounted - loading KPIs");
            // Get date range from props if available
            const dateRange = this.props.dateRange || null;
            
            // Defer loading to avoid blocking initial render
            if (window.requestIdleCallback) {
                requestIdleCallback(() => {
                    this.loadKPIs(dateRange);
                    this.startAutoRefresh();
                }, { timeout: 1500 });
            } else {
                setTimeout(() => {
                    this.loadKPIs(dateRange);
            this.startAutoRefresh();
                }, 200);
            }
        });
        
        onWillUnmount(() => {
            this.stopAutoRefresh();
            if (this._dateRangeDebounce) {
                clearTimeout(this._dateRangeDebounce);
            }
        });
        
        // Watch for dateRange prop changes (only reload if actually changed)
        this._lastDateRange = this.props.dateRange ? JSON.stringify(this.props.dateRange) : null;
        onWillUpdateProps((nextProps) => {
            const nextDateRange = nextProps.dateRange ? JSON.stringify(nextProps.dateRange) : null;
            if (this._lastDateRange !== nextDateRange) {
                this._lastDateRange = nextDateRange;
                console.log("📅 Date range changed in SalesPosKPIWidget, reloading KPIs");
                // Debounce to avoid rapid reloads
                if (this._dateRangeDebounce) {
                    clearTimeout(this._dateRangeDebounce);
                }
                this._dateRangeDebounce = setTimeout(() => {
                    this.loadKPIs(nextProps.dateRange || null);
                }, 300);
            }
        });
    }

    async loadKPIs(dateRange = null) {
        try {
            this.state.loading = true;
            const params = {};
            if (dateRange && dateRange.startDate && dateRange.endDate) {
                params.start_date = dateRange.startDate;
                params.end_date = dateRange.endDate;
            }
            const result = await this.rpc("/dashboard/get_sales_pos_kpis", params);
            
            if (result && result.success) {
                // Only set data, never execute actions from loadKPIs
                this.state.kpiData = result.data || {};
                this.state.alerts = (result.data && result.data.alerts) || [];
                // Explicitly ignore any action in the response to prevent auto-redirect
                if (result.action) {
                    console.warn("⚠️ Action found in KPI response, ignoring to prevent auto-redirect:", result.action);
                    delete result.action; // Remove action to prevent any accidental execution
                }
            } else {
                console.error("Error loading KPIs:", result?.error || "Unknown error");
            }
        } catch (error) {
            console.error("Error loading Sales & POS KPIs:", error);
        } finally {
            this.state.loading = false;
        }
    }

    async checkAlerts() {
        try {
            const result = await this.rpc("/dashboard/check_alerts", {});
            if (result.success) {
                this.state.alerts = result.alerts || [];
            }
        } catch (error) {
            console.error("Error checking alerts:", error);
        }
    }

    startAutoRefresh() {
        if (this.state.autoRefresh) {
            this.refreshTimer = setInterval(() => {
                // Use current dateRange from props
                const dateRange = this.props.dateRange || null;
                this.loadKPIs(dateRange);
                this.checkAlerts();
            }, this.state.refreshInterval);
        }
    }
    

    stopAutoRefresh() {
        if (this.refreshTimer) {
            clearInterval(this.refreshTimer);
            this.refreshTimer = null;
        }
    }

    toggleAutoRefresh() {
        this.state.autoRefresh = !this.state.autoRefresh;
        if (this.state.autoRefresh) {
            this.startAutoRefresh();
        } else {
            this.stopAutoRefresh();
        }
    }

    handleViewOrdersClick(ev) {
        // Prevent any automatic triggering
        ev.preventDefault();
        ev.stopPropagation();
        console.log("🔵 View Orders button clicked explicitly");
        this.executeAction('drill_down_orders', null);
    }

    handleOpenSessionClick(ev, sessionId) {
        ev.preventDefault();
        ev.stopPropagation();
        console.log("🔵 Open Session button clicked explicitly for session:", sessionId);
        this.executeAction('open_session', sessionId);
    }

    handleForceCloseClick(ev, sessionId) {
        ev.preventDefault();
        ev.stopPropagation();
        console.log("🔵 Force Close button clicked explicitly for session:", sessionId);
        this.executeAction('force_close', sessionId);
    }

    async executeAction(actionType, sessionId = null) {
        try {
            // Only execute actions when explicitly called by user interaction
            if (!actionType) {
                console.warn("⚠️ executeAction called without actionType - ignoring");
                return;
            }
            
            console.log("🔵 executeAction called with:", { actionType, sessionId });
            
            const result = await this.rpc("/dashboard/pos_action", {
                action_type: actionType,
                session_id: sessionId,
            });
            
            if (result && result.success && result.action) {
                // Only execute action if explicitly requested via user interaction
                console.log("✅ Executing action:", result.action);
                await this.action.doAction(result.action);
            } else if (result && result.success && result.message) {
                // Show success message
                console.log("Success:", result.message);
                await this.loadKPIs(); // Refresh after action
            } else {
                // Don't show error for closed sessions - it's expected behavior
                if (result?.error && !result.error.includes("already closed")) {
                    console.error("Action error:", result.error);
                } else if (result?.error) {
                    console.log("ℹ️ Session already closed (expected):", result.error);
                }
            }
        } catch (error) {
            console.error("❌ Error executing action:", error);
        }
    }

    getAlertIcon(severity) {
        switch (severity) {
            case 'critical':
                return '⚠️';
            case 'warning':
                return '⚠';
            default:
                return 'ℹ️';
        }
    }

    getAlertClass(severity) {
        switch (severity) {
            case 'critical':
                return 'alert-critical';
            case 'warning':
                return 'alert-warning';
            default:
                return 'alert-info';
        }
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

SalesPosKPIWidget.template = xml`
    <div class="ult_sales_pos_kpi_widget">
        <div class="ult_widget_header">
            <h2>🔥 Sales &amp; POS (Real-time)</h2>
            <div class="ult_widget_actions">
                <button class="btn btn-sm btn-secondary" t-on-click="toggleAutoRefresh">
                    <t t-if="state.autoRefresh">⏸️ Pause</t>
                    <t t-else="">▶️ Resume</t>
                </button>
                <button class="btn btn-sm btn-primary" t-on-click="loadKPIs">🔄 Refresh</button>
            </div>
        </div>

        <!-- Alerts Section -->
        <div class="ult_alerts_section" t-if="state.alerts.length > 0">
            <h3>🚨 Alerts</h3>
            <div class="ult_alerts_list">
                <t t-foreach="state.alerts" t-as="alert" t-key="alert.id">
                    <div class="ult_alert_item" t-att-class="getAlertClass(alert.severity)">
                        <span class="ult_alert_icon" t-esc="getAlertIcon(alert.severity)"/>
                        <div class="ult_alert_content">
                            <div class="ult_alert_name" t-esc="alert.name"/>
                            <div class="ult_alert_message" t-esc="alert.message"/>
                            <div class="ult_alert_actions" t-if="alert.session_id">
                                <button class="btn btn-xs btn-primary" 
                                        type="button"
                                        t-on-click="(ev) => this.handleOpenSessionClick(ev, alert.session_id)">
                                    Open Session
                                </button>
                                <button class="btn btn-xs btn-danger" 
                                        type="button"
                                        t-on-click="(ev) => this.handleForceCloseClick(ev, alert.session_id)">
                                    Force Close
                                </button>
                            </div>
                        </div>
                    </div>
                </t>
            </div>
        </div>

        <!-- KPIs Section -->
        <div class="ult_kpis_section" t-if="!state.loading and state.kpiData">
            <div class="ult_kpi_grid_realtime">
                <!-- Today Sales -->
                <div class="ult_kpi_card ult_kpi_primary">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Today Sales</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value">
                            <span t-esc="this.DashboardUtils.formatCurrency(state.kpiData.today_sales_amount || 0)"/>
                        </div>
                        <div class="ult_kpi_sub_value">
                            <span t-esc="state.kpiData.today_sales_orders || 0"/> orders
                        </div>
                    </div>
                    <div class="ult_kpi_card_footer">
                        <button class="btn btn-xs btn-link" 
                                type="button"
                                t-on-click="(ev) => this.handleViewOrdersClick(ev)">
                            View Orders →
                        </button>
                    </div>
                </div>

                <!-- POS vs Backend -->
                <div class="ult_kpi_card">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">POS vs Backend</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_comparison">
                            <div class="ult_kpi_comparison_item">
                                <span class="ult_kpi_label">POS:</span>
                                <span class="ult_kpi_value" t-esc="this.DashboardUtils.formatCurrency(state.kpiData.pos_sales_amount || 0)"/>
                                <span class="ult_kpi_count">(<span t-esc="state.kpiData.pos_sales_orders || 0"/>)</span>
                            </div>
                            <div class="ult_kpi_comparison_item">
                                <span class="ult_kpi_label">Backend:</span>
                                <span class="ult_kpi_value" t-esc="this.DashboardUtils.formatCurrency(state.kpiData.backend_sales_amount || 0)"/>
                                <span class="ult_kpi_count">(<span t-esc="state.kpiData.backend_sales_orders || 0"/>)</span>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Average Basket Value -->
                <div class="ult_kpi_card">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Average Basket</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value">
                            <span t-esc="this.DashboardUtils.formatCurrency(state.kpiData.average_basket_value || 0)"/>
                        </div>
                    </div>
                </div>

                <!-- Refunds -->
                <div class="ult_kpi_card" t-att-class="state.kpiData.refunds_amount > 1000 ? 'ult_kpi_warning' : ''">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Refunds Today</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value">
                            <span t-esc="this.DashboardUtils.formatCurrency(state.kpiData.refunds_amount || 0)"/>
                        </div>
                        <div class="ult_kpi_sub_value">
                            <span t-esc="state.kpiData.refunds_count || 0"/> refunds
                        </div>
                    </div>
                </div>
            </div>

            <!-- Active POS Sessions -->
            <div class="ult_pos_sessions" t-if="state.kpiData.active_pos_sessions and state.kpiData.active_pos_sessions.length > 0">
                <h3>💵 Active POS Sessions</h3>
                <div class="ult_pos_sessions_list">
                    <t t-foreach="state.kpiData.active_pos_sessions" t-as="session" t-key="session.id">
                        <div class="ult_pos_session_item">
                            <div class="ult_pos_session_info">
                                <span class="ult_pos_session_name" t-esc="session.name"/>
                                <span class="ult_pos_session_config" t-esc="session.config_name"/>
                                <span class="ult_pos_session_user" t-esc="session.user_name"/>
                            </div>
                            <div class="ult_pos_session_actions">
                                <button class="btn btn-xs btn-primary" 
                                        type="button"
                                        t-on-click="(ev) => this.handleOpenSessionClick(ev, session.id)">
                                    Open
                                </button>
                                <button class="btn btn-xs btn-danger" 
                                        type="button"
                                        t-on-click="(ev) => this.handleForceCloseClick(ev, session.id)">
                                    Force Close
                                </button>
                                <button class="btn btn-xs btn-secondary" 
                                        type="button"
                                        t-on-click="(ev) => { ev.preventDefault(); ev.stopPropagation(); this.executeAction('drill_down_orders', session.id); }">
                                    View Orders
                                </button>
                            </div>
                        </div>
                    </t>
                </div>
            </div>
        </div>

        <!-- Loading State -->
        <div class="ult_loading" t-if="state.loading">
            Loading KPIs...
        </div>
    </div>
`;

SalesPosKPIWidget.components = {};
SalesPosKPIWidget.props = {
    dateRange: { type: Object, optional: true },
};

