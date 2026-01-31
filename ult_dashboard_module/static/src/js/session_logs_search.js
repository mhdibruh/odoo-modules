/** @odoo-module **/

import { Component, onMounted, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { AdvancedSearchPanel } from "./advanced_search_panel";

/**
 * Session Logs Advanced Search Component
 * Extends AdvancedSearchPanel for session logs search
 */
export class SessionLogsSearch extends AdvancedSearchPanel {
    setup() {
        super.setup();
        this.rpc = useService("rpc");
        this.action = useService("action");
        
        onMounted(() => {
            this.performSearch();
        });
    }

    /**
     * Perform search for session logs
     */
    async performSearch(append = false) {
        try {
            this.state.loading = true;
            
            const result = await this.rpc("/dashboard/search_session_logs", {
                search_term: this.state.searchTerm || '',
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
                }
            }
        } catch (error) {
            console.error("Error performing search:", error);
            if (!append) {
                this.state.results = [];
            }
        } finally {
            this.state.loading = false;
        }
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
}

SessionLogsSearch.template = xml`
    <div class="ult_session_logs_search">
        <div class="ult_search_header">
            <div class="ult_search_input_container">
                <i class="fa fa-search ult_search_icon"></i>
                <input 
                    type="text"
                    class="ult_search_input"
                    t-ref="searchInput"
                    placeholder="Search by user name..."
                    t-on-input="onSearchInput"
                    t-att-value="state.searchTerm"
                />
                <button 
                    class="btn btn-sm btn-link ult_search_clear"
                    t-if="state.searchTerm"
                    t-on-click="clearSearch"
                    title="Clear search">
                    <i class="fa fa-times"></i>
                </button>
            </div>
        </div>

        <!-- Results Counter -->
        <div class="ult_search_results_counter" t-if="state.total > 0">
            Showing <strong><t t-esc="state.results.length"/></strong> of <strong><t t-esc="state.total"/></strong> records
        </div>

        <!-- Results Table -->
        <div class="ult_search_results_container" t-if="!state.loading and state.results.length > 0">
            <table class="ult_users_table ult_search_table">
                <thead>
                    <tr>
                        <th>Date</th>
                        <th>User Name</th>
                        <th>Function</th>
                        <th>Message</th>
                        <th>Path</th>
                    </tr>
                </thead>
                <tbody>
                    <t t-foreach="state.results" t-as="log" t-key="log.id">
                        <tr>
                            <td t-esc="log.date_display || formatDate(log.date)"/>
                            <td>
                                <a href="#" t-if="log.user_id" t-on-click.prevent="() => this.openUser(log.user_id)">
                                    <i class="fa fa-user"></i> <span t-esc="log.name"/>
                                </a>
                                <span t-else="" t-esc="log.name"/>
                            </td>
                            <td t-esc="log.func"/>
                            <td class="ult_users_log_message" t-esc="log.message"/>
                            <td class="ult_users_log_path" t-esc="log.path"/>
                        </tr>
                    </t>
                </tbody>
            </table>
        </div>

        <!-- Loading State -->
        <div class="ult_search_loading" t-if="state.loading">
            <div class="ult_loading_spinner"></div>
            <p>Loading session logs...</p>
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
            <p>No session logs found</p>
            <p class="ult_search_empty_hint">Try searching by user name</p>
        </div>
    </div>
`;

