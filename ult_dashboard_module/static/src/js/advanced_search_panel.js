/** @odoo-module **/

import { Component, onMounted, useState, useRef, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

/**
 * Reusable Advanced Search Panel Component
 * Provides search input, filters, and pagination
 */
export class AdvancedSearchPanel extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.action = useService("action");
        this.searchInputRef = useRef("searchInput");
        
        this.state = useState({
            searchTerm: '',
            showAdvancedFilters: false,
            loading: false,
            results: [],
            total: 0,
            offset: 0,
            limit: 15,
            hasMore: false,
        });

        // Debounce timer
        this.searchDebounceTimer = null;
        
        // Note: onMounted will be called after child class setup completes
        // Child classes should call performSearch in their own onMounted if needed
    }

    /**
     * Debounced search - waits 300ms after user stops typing
     */
    onSearchInput(event) {
        const value = event.target.value;
        this.state.searchTerm = value;
        this.state.offset = 0; // Reset to first page
        
        // Clear previous timer
        if (this.searchDebounceTimer) {
            clearTimeout(this.searchDebounceTimer);
        }
        
        // Set new timer
        this.searchDebounceTimer = setTimeout(() => {
            this.performSearch();
        }, 300);
    }

    /**
     * Clear search and reset
     */
    clearSearch() {
        this.state.searchTerm = '';
        this.state.offset = 0;
        if (this.searchInputRef.el) {
            this.searchInputRef.el.value = '';
        }
        this.performSearch();
    }

    /**
     * Toggle advanced filters panel
     */
    toggleAdvancedFilters() {
        this.state.showAdvancedFilters = !this.state.showAdvancedFilters;
    }

    /**
     * Load next page of results
     */
    async loadMore() {
        if (this.state.loading || !this.state.hasMore) {
            return;
        }
        
        this.state.offset += this.state.limit;
        await this.performSearch(true); // Append mode
    }

    /**
     * Perform search - to be implemented by child components
     */
    async performSearch(append = false) {
        // This should be overridden by child components
        throw new Error("performSearch must be implemented by child component");
    }

    /**
     * Format date for display
     */
    formatDate(dateString) {
        if (!dateString) return 'N/A';
        try {
            const date = new Date(dateString);
            return date.toLocaleString();
        } catch (e) {
            return dateString;
        }
    }

    /**
     * Get DashboardUtils
     */
    get DashboardUtils() {
        return DashboardUtils;
    }
}

AdvancedSearchPanel.template = xml`
    <div class="ult_advanced_search_panel">
        <!-- Search Header -->
        <div class="ult_search_header">
            <div class="ult_search_input_container">
                <i class="fa fa-search ult_search_icon"></i>
                <input 
                    type="text"
                    class="ult_search_input"
                    t-ref="searchInput"
                    placeholder="Search..."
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
            <div class="ult_search_actions">
                <button 
                    class="btn btn-sm btn-secondary"
                    t-on-click="toggleAdvancedFilters"
                    t-att-class="state.showAdvancedFilters ? 'active' : ''">
                    <i class="fa fa-filter"></i> Advanced Filters
                </button>
            </div>
        </div>

        <!-- Results Counter -->
        <div class="ult_search_results_counter" t-if="state.total > 0">
            Showing <strong><t t-esc="state.results.length"/></strong> of <strong><t t-esc="state.total"/></strong> records
        </div>

        <!-- Loading State -->
        <div class="ult_search_loading" t-if="state.loading">
            <div class="ult_loading_spinner"></div>
            <p>Loading results...</p>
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
            <p>No results found</p>
            <p class="ult_search_empty_hint">Try adjusting your search criteria</p>
        </div>
    </div>
`;

