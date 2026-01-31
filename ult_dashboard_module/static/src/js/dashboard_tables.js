/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, onMounted, onWillUnmount, useRef, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";
import { ExportUtils } from "./export_utils";

/**
 * Table component for displaying data tables
 */
export class DashboardTable extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.tableRef = useRef("table");
        this.state = useState({
            data: [],
            originalData: [], // Store original data before filtering
            columns: [],
            loading: true,
            valuesHidden: false,
            sortBy: null,
            sortOrder: 'asc', // 'asc' or 'desc'
            groupBy: null,
            limit: 50, // Default limit
            filteredData: [], // Filtered and grouped data
        });
        this.observer = null;
        this.isVisible = false;

        onMounted(() => {
            // Use Intersection Observer for lazy loading
            if ('IntersectionObserver' in window) {
                this.observer = new IntersectionObserver((entries) => {
                    entries.forEach(entry => {
                        if (entry.isIntersecting && !this.isVisible) {
                            this.isVisible = true;
                            this.loadTableData();
                            // Unobserve after loading
                            this.observer.unobserve(entry.target);
                        }
                    });
                }, {
                    rootMargin: '50px' // Start loading 50px before visible
                });
                
                // Wait for DOM to be ready
                setTimeout(() => {
                    const table = this.tableRef.el;
                    if (table) {
                        this.observer.observe(table);
                    } else {
                        // Fallback if observer fails
                        this.loadTableData();
                    }
                }, 100);
            } else {
                // Fallback for browsers without IntersectionObserver
                this.loadTableData();
            }
        });
        
        onWillUnmount(() => {
            if (this.observer) {
                this.observer.disconnect();
            }
        });
    }

    async loadTableData() {
        try {
            this.state.loading = true;
            
            // Check if widget has sample data (for demo purposes)
            if (this.props.widget.sampleData && this.props.widget.sampleData.length > 0) {
                this.processTableData(this.props.widget.sampleData);
                this.state.loading = false;
                return;
            }

            const result = await this.rpc("/dashboard/get_table_data", {
                widget_id: this.props.widget.id,
            });

            if (result.success && result.data && result.data.length > 0) {
                this.processTableData(result.data);
            } else {
                this.state.data = [];
                this.state.columns = [];
            }
        } catch (error) {
            console.error("Error loading table data:", error);
            this.state.data = [];
            this.state.columns = [];
        } finally {
            this.state.loading = false;
        }
    }

    processTableData(data) {
        if (data.length === 0) return;

        // Extract columns from first row
        const columns = Object.keys(data[0]);
        this.state.columns = columns;
        this.state.originalData = data;
        this.applyFilters();
    }

    /**
     * Apply filters, sorting, grouping, and limit
     */
    applyFilters() {
        let filtered = [...this.state.originalData];

        // Group by
        if (this.state.groupBy && this.state.columns.includes(this.state.groupBy)) {
            const grouped = {};
            filtered.forEach(row => {
                const key = row[this.state.groupBy] || 'N/A';
                if (!grouped[key]) {
                    grouped[key] = [];
                }
                grouped[key].push(row);
            });
            // Flatten grouped data (could be enhanced to show groups)
            filtered = Object.values(grouped).flat();
        }

        // Sort
        if (this.state.sortBy && this.state.columns.includes(this.state.sortBy)) {
            filtered.sort((a, b) => {
                const aVal = a[this.state.sortBy];
                const bVal = b[this.state.sortBy];
                let comparison = 0;
                
                if (aVal === null || aVal === undefined) comparison = 1;
                else if (bVal === null || bVal === undefined) comparison = -1;
                else if (typeof aVal === 'number' && typeof bVal === 'number') {
                    comparison = aVal - bVal;
                } else {
                    comparison = String(aVal).localeCompare(String(bVal));
                }
                
                return this.state.sortOrder === 'asc' ? comparison : -comparison;
            });
        }

        // Limit
        filtered = filtered.slice(0, this.state.limit);

        this.state.filteredData = filtered;
        this.state.data = filtered;
    }

    /**
     * Sort table by column
     */
    sortByColumn(column) {
        if (this.state.sortBy === column) {
            // Toggle sort order
            this.state.sortOrder = this.state.sortOrder === 'asc' ? 'desc' : 'asc';
        } else {
            this.state.sortBy = column;
            this.state.sortOrder = 'asc';
        }
        this.applyFilters();
    }

    /**
     * Group table by column
     */
    groupByColumn(column) {
        if (this.state.groupBy === column) {
            this.state.groupBy = null;
        } else {
            this.state.groupBy = column;
        }
        this.applyFilters();
    }

    /**
     * Set limit
     */
    setLimit(limit) {
        this.state.limit = parseInt(limit) || 50;
        this.applyFilters();
    }

    formatCellValue(value) {
        if (value === null || value === undefined) return '';
        if (typeof value === 'boolean') return value ? '☑' : '';
        if (typeof value === 'number') {
            return DashboardUtils.formatNumber(value, 2);
        }
        if (value instanceof Date) {
            return value.toLocaleDateString();
        }
        if (typeof value === 'object' && value.name) {
            return value.name;
        }
        return String(value);
    }

    /**
     * Export table data
     */
    exportTable(format = 'csv') {
        if (this.state.data.length === 0) {
            console.warn('No data to export');
            return;
        }

        const filename = `${this.props.widget.name.replace(/[^a-z0-9]/gi, '_')}_${new Date().toISOString().split('T')[0]}`;
        
        if (format === 'csv') {
            ExportUtils.exportToCSV(this.state.data, `${filename}.csv`);
        } else if (format === 'excel') {
            ExportUtils.exportToExcel(this.state.data, `${filename}.xlsx`);
        } else if (format === 'pdf') {
            const tableElement = this.tableRef?.el?.querySelector('table');
            if (tableElement) {
                ExportUtils.exportToPDF(tableElement, `${filename}.pdf`);
            }
        }
    }

    /**
     * Toggle show/hide table values
     */
    toggleValues() {
        this.state.valuesHidden = !this.state.valuesHidden;
    }
}

DashboardTable.template = xml`
    <div class="ult_table_container" t-ref="table">
        <div class="ult_table_header">
            <span class="ult_table_title" t-esc="props.widget.name"/>
            <div class="ult_table_actions" t-if="!state.loading and state.originalData.length > 0">
                <!-- Filters Dropdown -->
                <div class="ult_table_filters">
                    <button class="ult_widget_action_btn" title="Filters">
                        <i class="fa fa-filter"></i>
                    </button>
                    <div class="ult_table_filters_dropdown">
                        <div class="ult_filter_group">
                            <label>Sort By:</label>
                            <select t-att-value="state.sortBy || ''" 
                                    t-on-change="(ev) => ev.target.value ? this.sortByColumn(ev.target.value) : (this.state.sortBy = null, this.applyFilters())">
                                <option value="">None</option>
                                <t t-foreach="state.columns" t-as="col" t-key="col">
                                    <option t-att-value="col" t-esc="col"/>
                                </t>
                            </select>
                            <button t-if="state.sortBy" 
                                    class="ult_filter_toggle" 
                                    t-on-click="() => this.sortByColumn(state.sortBy)"
                                    t-att-title="state.sortOrder === 'asc' ? 'Descending' : 'Ascending'">
                                <i class="fa" t-att-class="state.sortOrder === 'asc' ? 'fa-sort-asc' : 'fa-sort-desc'"></i>
                            </button>
                        </div>
                        <div class="ult_filter_group">
                            <label>Group By:</label>
                            <select t-att-value="state.groupBy || ''" 
                                    t-on-change="(ev) => ev.target.value ? this.groupByColumn(ev.target.value) : (this.state.groupBy = null, this.applyFilters())">
                                <option value="">None</option>
                                <t t-foreach="state.columns" t-as="col" t-key="col">
                                    <option t-att-value="col" t-esc="col"/>
                                </t>
                            </select>
                        </div>
                        <div class="ult_filter_group">
                            <label>Limit:</label>
                            <select t-att-value="state.limit" 
                                    t-on-change="(ev) => this.setLimit(ev.target.value)">
                                <option value="25">25</option>
                                <option value="50">50</option>
                                <option value="100">100</option>
                                <option value="200">200</option>
                                <option value="500">500</option>
                                <option value="-1">All</option>
                            </select>
                        </div>
                    </div>
                </div>
                <button class="ult_widget_action_btn" 
                        t-att-title="state.valuesHidden ? 'Show Values' : 'Hide Values'"
                        t-on-click="() => this.toggleValues()">
                    <i class="fa" t-att-class="state.valuesHidden ? 'fa-eye-slash' : 'fa-eye'"></i>
                </button>
                <button class="ult_widget_action_btn" 
                        t-on-click="() => this.exportTable('csv')" 
                        title="Export to CSV">
                    <i class="fa fa-file-csv"></i>
                </button>
                <button class="ult_widget_action_btn" 
                        t-on-click="() => this.exportTable('excel')" 
                        title="Export to Excel">
                    <i class="fa fa-file-excel"></i>
                </button>
                <button class="ult_widget_action_btn" 
                        t-on-click="() => this.exportTable('pdf')" 
                        title="Export to PDF">
                    <i class="fa fa-file-pdf"></i>
                </button>
            </div>
        </div>
        <div class="ult_table_content" t-if="!state.loading and state.data.length > 0" t-att-class="{'ult_values_hidden': state.valuesHidden}">
            <div class="ult_table_info" t-if="state.originalData.length > state.data.length">
                Showing <t t-esc="state.data.length"/> of <t t-esc="state.originalData.length"/> rows
            </div>
            <table class="ult_table">
                <thead class="ult_table_head">
                    <tr>
                        <t t-foreach="state.columns" t-as="column" t-key="column">
                            <th class="ult_table_sortable" 
                                t-on-click="() => this.sortByColumn(column)"
                                t-att-class="{'ult_sorted': state.sortBy === column}">
                                <span t-esc="column"/>
                                <i t-if="state.sortBy === column" 
                                   class="fa" 
                                   t-att-class="state.sortOrder === 'asc' ? 'fa-sort-asc' : 'fa-sort-desc'"></i>
                            </th>
                        </t>
                    </tr>
                </thead>
                <tbody class="ult_table_body">
                    <t t-foreach="state.data" t-as="row" t-key="row_index">
                        <tr>
                            <t t-foreach="state.columns" t-as="column" t-key="column">
                                <td t-esc="this.formatCellValue(row[column])"/>
                            </t>
                        </tr>
                    </t>
                </tbody>
            </table>
        </div>
        <div class="ult_dashboard_empty" t-if="!state.loading and state.data.length === 0">
            No data available
        </div>
        <div class="ult_dashboard_loading" t-if="state.loading">
            Loading...
        </div>
    </div>
`;
DashboardTable.props = {
    widget: { type: Object },
};
