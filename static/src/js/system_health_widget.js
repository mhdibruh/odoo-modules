/** @odoo-module **/

import { Component, onMounted, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

/**
 * System Health Widget
 * Shows slow queries, POS load times, cache stats, and failed cron jobs
 */
export class SystemHealthWidget extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.state = useState({
            loading: true,
            healthData: null,
            slowQueries: [],
            posLoadTimes: [],
            cacheStats: null,
            failedCrons: [],
        });

        onMounted(() => {
            this.loadHealthData();
        });
    }

    async loadHealthData() {
        this.state.loading = true;
        try {
            const result = await this.rpc("/dashboard/get_system_health");
            if (result.success) {
                this.state.healthData = result.data.health || {};
                this.state.slowQueries = result.data.slow_queries || [];
                this.state.posLoadTimes = result.data.pos_load_times || [];
                this.state.cacheStats = result.data.cache_stats || {};
                this.state.failedCrons = result.data.failed_crons || [];
            } else {
                console.error("Error loading system health data:", result.error);
            }
        } catch (error) {
            console.error("RPC Error loading system health data:", error);
        } finally {
            this.state.loading = false;
        }
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

SystemHealthWidget.template = xml`
    <div class="ult_system_health_widget">
        <div class="ult_widget_header">
            <h2>System Health</h2>
            <button class="btn btn-sm btn-info" t-on-click="loadHealthData">
                Refresh
            </button>
        </div>

        <div class="ult_health_content" t-if="!state.loading and state.healthData">
            <!-- Health Summary -->
            <div class="ult_health_summary_grid">
                <div class="ult_kpi_card" t-att-class="state.healthData.status === 'healthy' ? 'ult_kpi_success' : (state.healthData.status === 'warning' ? 'ult_kpi_warning' : 'ult_kpi_danger')">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">System Status</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value" t-esc="state.healthData.status || 'Unknown'"/>
                        <div class="ult_kpi_sub_value" t-esc="state.healthData.message || ''"/>
                    </div>
                </div>

                <div class="ult_kpi_card">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Cache Hit Rate</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value" t-esc="DashboardUtils.formatNumber(state.cacheStats.hit_rate || 0, 2) + '%'"/>
                        <div class="ult_kpi_sub_value" t-esc="'Hits: ' + (state.cacheStats.hits || 0) + ' / Misses: ' + (state.cacheStats.misses || 0)"/>
                    </div>
                </div>

                <div class="ult_kpi_card">
                    <div class="ult_kpi_card_header">
                        <span class="ult_kpi_card_title">Failed Cron Jobs</span>
                    </div>
                    <div class="ult_kpi_card_body">
                        <div class="ult_kpi_main_value" t-esc="state.failedCrons.length || 0"/>
                        <div class="ult_kpi_sub_value" t-esc="'Last 24 hours'"/>
                    </div>
                </div>
            </div>

            <!-- Slow Queries -->
            <div class="ult_health_section" t-if="state.slowQueries.length > 0">
                <h3>Slow Queries</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Query</th>
                                <th>Duration (ms)</th>
                                <th>Count</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.slowQueries" t-as="query" t-key="query.id">
                                <tr class="text-warning">
                                    <td t-esc="query.query || 'N/A'"/>
                                    <td t-esc="DashboardUtils.formatNumber(query.duration || 0, 2)"/>
                                    <td t-esc="query.count || 0"/>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- POS Load Times -->
            <div class="ult_health_section" t-if="state.posLoadTimes.length > 0">
                <h3>POS Load Times</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Session</th>
                                <th>Load Time (s)</th>
                                <th>Status</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.posLoadTimes" t-as="load" t-key="load.id">
                                <tr t-att-class="(load.load_time || 0) > 5 ? 'text-warning' : ''">
                                    <td t-esc="load.session_name || 'N/A'"/>
                                    <td t-esc="DashboardUtils.formatNumber(load.load_time || 0, 2)"/>
                                    <td t-esc="load.status || 'N/A'"/>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Failed Cron Jobs -->
            <div class="ult_health_section" t-if="state.failedCrons.length > 0">
                <h3>Failed Cron Jobs</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Cron Job</th>
                                <th>Last Run</th>
                                <th>Error</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.failedCrons" t-as="cron" t-key="cron.id">
                                <tr class="text-danger">
                                    <td t-esc="cron.name || 'N/A'"/>
                                    <td t-esc="cron.last_run || 'N/A'"/>
                                    <td t-esc="cron.error || 'N/A'"/>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <!-- Loading State -->
        <div class="ult_loading" t-if="state.loading">
            Loading system health data...
        </div>

        <!-- Empty State -->
        <div class="ult_dashboard_empty" t-if="!state.loading and !state.healthData">
            No system health data available
        </div>
    </div>
`;

SystemHealthWidget.components = {};
SystemHealthWidget.props = {};

