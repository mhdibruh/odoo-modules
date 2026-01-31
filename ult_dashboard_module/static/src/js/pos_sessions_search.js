/** @odoo-module **/

import { Component, onMounted, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { AdvancedSearchPanel } from "./advanced_search_panel";
import { xml } from "@odoo/owl";

/**
 * POS Sessions Advanced Search Component
 * Extends AdvancedSearchPanel for POS sessions search
 */
export class PosSessionsSearch extends AdvancedSearchPanel {
    setup() {
        super.setup();
        this.rpc = useService("rpc");
        this.action = useService("action");
        this.orm = useService("orm");
        
        this.state = useState({
            ...this.state,
            userFilter: null,
            configFilter: null,
            stateFilter: null,
            users: [],
            configs: [],
        });

        onMounted(async () => {
            await this.loadFilterOptions();
            await this.performSearch();
        });
    }

    /**
     * Load filter options (users and configs)
     */
    async loadFilterOptions() {
        try {
            // Load POS configs
            const configsResult = await this.rpc("/dashboard/get_pos_configs", {});
            if (configsResult && configsResult.success) {
                this.state.configs = configsResult.data || [];
            }

            // Load users (POS users)
            try {
                const users = await this.orm.searchRead(
                    "res.users",
                    [["active", "=", true]],
                    ["id", "name", "login"],
                    { limit: 100, order: "name" }
                );
                this.state.users = users.map(u => ({
                    id: u.id,
                    name: u.name || u.login || 'N/A',
                }));
            } catch (e) {
                console.warn("Could not load users:", e);
                this.state.users = [];
            }
        } catch (error) {
            console.error("Error loading filter options:", error);
        }
    }

    /**
     * Perform search for POS sessions
     */
    async performSearch(append = false) {
        try {
            this.state.loading = true;
            
            const result = await this.rpc("/dashboard/search_pos_sessions", {
                search_term: this.state.searchTerm || '',
                user_id: this.state.userFilter || null,
                config_id: this.state.configFilter || null,
                state: this.state.stateFilter || null,
                offset: this.state.offset,
                limit: this.state.limit,
            });

            if (result && result.success) {
                if (append) {
                    // Append to existing results
                    this.state.results = [...this.state.results, ...result.data];
                } else {
                    // Replace results
                    this.state.results = result.data || [];
                }
                
                this.state.total = result.total || 0;
                this.state.hasMore = (this.state.offset + this.state.limit) < this.state.total;
            } else {
                console.error("Search error:", result?.error);
                if (!append) {
                    this.state.results = [];
                    this.state.total = 0;
                }
            }
        } catch (error) {
            console.error("Error performing search:", error);
            if (!append) {
                this.state.results = [];
                this.state.total = 0;
            }
        } finally {
            this.state.loading = false;
        }
    }

    /**
     * Handle filter change
     */
    onFilterChange(filterType, value) {
        if (filterType === 'user') {
            this.state.userFilter = value ? parseInt(value) : null;
        } else if (filterType === 'config') {
            this.state.configFilter = value ? parseInt(value) : null;
        } else if (filterType === 'state') {
            this.state.stateFilter = value || null;
        }
        
        this.state.offset = 0; // Reset to first page
        this.performSearch();
    }

    /**
     * Clear all filters
     */
    clearFilters() {
        this.state.userFilter = null;
        this.state.configFilter = null;
        this.state.stateFilter = null;
        this.state.searchTerm = '';
        this.state.offset = 0;
        if (this.searchInputRef.el) {
            this.searchInputRef.el.value = '';
        }
        this.performSearch();
    }

    /**
     * Open POS session
     */
    async openSession(sessionId) {
        if (!sessionId) return;
        
        await this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'POS Session',
            res_model: 'pos.session',
            res_id: sessionId,
            views: [[false, 'form']],
            target: 'current',
        });
    }

    /**
     * Open user form
     */
    async openUser(userId) {
        if (!userId) return;
        
        await this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'User',
            res_model: 'res.users',
            res_id: userId,
            views: [[false, 'form']],
            target: 'current',
        });
    }

    /**
     * Get state badge class
     */
    getStateClass(state) {
        if (!state) return '';
        const stateLower = state.toLowerCase();
        return `ult_users_status_${stateLower}`;
    }
}

PosSessionsSearch.template = xml`
    <div class="ult_pos_sessions_search">
        <div class="ult_search_header">
            <div class="ult_search_input_container">
                <i class="fa fa-search ult_search_icon"></i>
                <input 
                    type="text"
                    class="ult_search_input"
                    t-ref="searchInput"
                    placeholder="Search by user or config name..."
                    t-on-input="onSearchInput"
                    t-att-value="state.searchTerm"
                />
                <button 
                    class="btn btn-sm btn-link ult_search_clear"
                    t-if="state.searchTerm || state.userFilter || state.configFilter || state.stateFilter"
                    t-on-click="clearFilters"
                    title="Clear all filters">
                    <i class="fa fa-times"></i>
                </button>
            </div>
            <div class="ult_search_actions">
                <button 
                    class="btn btn-sm btn-secondary"
                    t-on-click="toggleAdvancedFilters"
                    t-att-class="state.showAdvancedFilters ? 'active' : ''">
                    <i class="fa fa-filter"></i> Advanced Filters
                </button>
            </div>
        </div>

        <!-- Advanced Filters Panel -->
        <div class="ult_advanced_filters_panel" t-if="state.showAdvancedFilters">
            <div class="ult_filters_grid">
                <div class="ult_filter_item">
                    <label>User:</label>
                    <select 
                        class="form-control"
                        t-on-change="(ev) => this.onFilterChange('user', ev.target.value)">
                        <option value="">All Users</option>
                        <t t-foreach="state.users" t-as="user" t-key="user.id">
                            <option 
                                t-att-value="user.id"
                                t-att-selected="state.userFilter === user.id ? 'selected' : undefined">
                                <t t-esc="user.name"/>
                            </option>
                        </t>
                    </select>
                </div>
                
                <div class="ult_filter_item">
                    <label>POS Config:</label>
                    <select 
                        class="form-control"
                        t-on-change="(ev) => this.onFilterChange('config', ev.target.value)">
                        <option value="">All Configs</option>
                        <t t-foreach="state.configs" t-as="config" t-key="config.id">
                            <option 
                                t-att-value="config.id"
                                t-att-selected="state.configFilter === config.id ? 'selected' : undefined">
                                <t t-esc="config.name"/>
                            </option>
                        </t>
                    </select>
                </div>
                
                <div class="ult_filter_item">
                    <label>State:</label>
                    <select 
                        class="form-control"
                        t-on-change="(ev) => this.onFilterChange('state', ev.target.value)">
                        <option value="">All States</option>
                        <option value="opened" t-att-selected="state.stateFilter === 'opened' ? 'selected' : undefined">Opened</option>
                        <option value="closed" t-att-selected="state.stateFilter === 'closed' ? 'selected' : undefined">Closed</option>
                    </select>
                </div>
            </div>
        </div>

        <!-- Results Counter -->
        <div class="ult_search_results_counter" t-if="state.total >= 0">
            <t t-if="state.results.length > 0">
                Showing <strong><t t-esc="state.results.length"/></strong> of <strong><t t-esc="state.total"/></strong> records
            </t>
            <t t-else="">
                Showing <strong>0</strong> of <strong><t t-esc="state.total"/></strong> records
            </t>
        </div>

        <!-- Results Table -->
        <div class="ult_search_results_container" t-if="!state.loading and state.results.length > 0">
            <table class="ult_users_table ult_search_table">
                <thead>
                    <tr>
                        <th>Session Name</th>
                        <th>User</th>
                        <th>Config</th>
                        <th>State</th>
                        <th>Start At</th>
                        <th>Stop At</th>
                        <th>Duration (h)</th>
                        <th>Balance</th>
                        <th>Orders</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    <t t-foreach="state.results" t-as="session" t-key="session.id">
                        <tr>
                            <td>
                                <a href="#" t-on-click.prevent="() => this.openSession(session.id)">
                                    <t t-esc="session.name"/>
                                </a>
                            </td>
                            <td>
                                <a href="#" t-if="session.user_id" t-on-click.prevent="() => this.openUser(session.user_id)">
                                    <i class="fa fa-user"></i> <span t-esc="session.user_name"/>
                                </a>
                                <span t-else="" t-esc="session.user_name"/>
                            </td>
                            <td t-esc="session.config_name"/>
                            <td>
                                <span class="ult_users_status" t-att-class="getStateClass(session.state)" t-esc="session.state_display"/>
                            </td>
                            <td t-esc="session.start_at_display"/>
                            <td t-esc="session.stop_at_display"/>
                            <td t-esc="session.duration || 'N/A'"/>
                            <td t-esc="DashboardUtils.formatCurrency(session.balance)"/>
                            <td t-esc="session.order_count"/>
                            <td>
                                <button 
                                    class="btn btn-xs btn-primary"
                                    t-on-click="() => this.openSession(session.id)"
                                    title="View Session">
                                    <i class="fa fa-eye"></i>
                                </button>
                            </td>
                        </tr>
                    </t>
                </tbody>
            </table>
        </div>

        <!-- Loading State -->
        <div class="ult_search_loading" t-if="state.loading">
            <div class="ult_loading_spinner"></div>
            <p>Loading POS sessions...</p>
        </div>

        <!-- Load More Button -->
        <div class="ult_search_load_more" t-if="state.hasMore and !state.loading">
            <button class="btn btn-primary" t-on-click="loadMore">
                Load More (Next <t t-esc="state.limit"/>)
            </button>
        </div>

        <!-- Empty State -->
        <div class="ult_search_empty" t-if="!state.loading and state.results.length === 0">
            <i class="fa fa-search"></i>
            <p>No POS sessions found</p>
            <p class="ult_search_empty_hint">Try adjusting your search criteria or filters</p>
        </div>
    </div>
`;

