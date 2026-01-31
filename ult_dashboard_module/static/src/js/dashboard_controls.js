/** @odoo-module **/

import { Component, useState, onMounted, xml } from "@odoo/owl";
import { DateRangeFilter } from "./date_range_filter";
import { ExportUtils } from "./export_utils";

/**
 * Dashboard Controls Component
 * Reusable component for date filter, export, and theme selector
 * Can be used across all dashboard pages
 */
export class DashboardControls extends Component {
    setup() {
        this.state = useState({
            theme: 'light',
        });

        onMounted(() => {
            this.loadTheme();
        });
    }

    /**
     * Load saved theme from localStorage
     */
    loadTheme() {
        try {
            const savedTheme = localStorage.getItem('ult_dashboard_theme');
            if (savedTheme) {
                this.state.theme = savedTheme;
                this.applyTheme(savedTheme);
            }
        } catch (e) {
            console.warn('Error loading theme:', e);
        }
    }

    /**
     * Apply theme to document
     */
    applyTheme(theme) {
        // Remove all theme classes
        document.body.classList.remove('ult_theme_dark', 'ult_theme_blue', 'ult_theme_purple');
        
        // Add new theme class if not light
        if (theme !== 'light') {
            document.body.classList.add(`ult_theme_${theme}`);
        }
    }

    /**
     * Handle date range change
     */
    onDateRangeChange(dateRange) {
        if (this.props.onDateRangeChange) {
            this.props.onDateRangeChange(dateRange);
        }
    }

    /**
     * Set theme
     */
    setTheme(theme) {
        this.state.theme = theme;
        this.applyTheme(theme);
        localStorage.setItem('ult_dashboard_theme', theme);
    }

    /**
     * Export dashboard data
     */
    async exportDashboard(format = 'csv') {
        try {
            // Get export data from parent component
            if (this.props.onExport) {
                const data = await this.props.onExport(format);
                if (data && data.length > 0) {
                    const filename = this.props.exportFilename || `dashboard_export_${new Date().toISOString().split('T')[0]}`;
                    
                    if (format === 'csv') {
                        ExportUtils.exportToCSV(data, `${filename}.csv`);
                    } else if (format === 'excel') {
                        ExportUtils.exportToExcel(data, `${filename}.xlsx`);
                    }
                } else {
                    console.warn('No data to export');
                }
            } else {
                // Fallback: try to export visible tables
                const tables = document.querySelectorAll('.ult_users_table, .ult_table_container table');
                if (tables.length > 0) {
                    const table = tables[0];
                    const data = this.tableToData(table);
                    if (data.length > 0) {
                        const filename = this.props.exportFilename || `dashboard_export_${new Date().toISOString().split('T')[0]}`;
                        if (format === 'csv') {
                            ExportUtils.exportToCSV(data, `${filename}.csv`);
                        } else if (format === 'excel') {
                            ExportUtils.exportToExcel(data, `${filename}.xlsx`);
                        }
                    }
                } else {
                    console.warn('No tables found to export');
                }
            }
        } catch (error) {
            console.error('Error exporting dashboard:', error);
        }
    }

    /**
     * Convert HTML table to data array
     */
    tableToData(table) {
        const data = [];
        const headers = [];
        
        // Get headers
        const headerRow = table.querySelector('thead tr');
        if (headerRow) {
            headerRow.querySelectorAll('th').forEach(th => {
                headers.push(th.textContent.trim());
            });
        }
        
        // Get rows
        table.querySelectorAll('tbody tr').forEach(row => {
            const rowData = {};
            const cells = row.querySelectorAll('td');
            cells.forEach((cell, index) => {
                if (headers[index]) {
                    rowData[headers[index]] = cell.textContent.trim();
                }
            });
            if (Object.keys(rowData).length > 0) {
                data.push(rowData);
            }
        });
        
        return data;
    }
}

DashboardControls.template = xml`
    <div class="ult_dashboard_controls_container">
        <!-- Date Range Filter -->
        <div class="ult_dashboard_date_filter_container" t-if="props.showDateFilter !== false">
            <DateRangeFilter onDateRangeChange="(dateRange) => this.onDateRangeChange(dateRange)"/>
            <div class="ult_dashboard_export_actions">
                <button class="btn btn-sm btn-success" title="Export to CSV" t-on-click="() => this.exportDashboard('csv')">
                    <i class="fa fa-file-csv"></i> CSV
                </button>
                <button class="btn btn-sm btn-success" title="Export to Excel" t-on-click="() => this.exportDashboard('excel')">
                    <i class="fa fa-file-excel"></i> Excel
                </button>
            </div>
        </div>

    </div>
`;

DashboardControls.components = { DateRangeFilter };

DashboardControls.props = {
    onDateRangeChange: { type: Function, optional: true },
    onExport: { type: Function, optional: true },
    exportFilename: { type: String, optional: true },
    showDateFilter: { type: Boolean, optional: true },
    showThemeSelector: { type: Boolean, optional: true },
};
