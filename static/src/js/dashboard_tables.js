/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, onMounted, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

/**
 * Table component for displaying data tables
 */
export class DashboardTable extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.state = useState({
            data: [],
            columns: [],
            loading: true,
        });

        onMounted(() => {
            this.loadTableData();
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
        this.state.data = data;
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
}

DashboardTable.template = xml`
    <div class="ult_table_container">
        <div class="ult_table_header">
            <span class="ult_table_title" t-esc="props.widget.name"/>
        </div>
        <div class="ult_table_content" t-if="!state.loading and state.data.length > 0">
            <table class="ult_table">
                <thead class="ult_table_head">
                    <tr>
                        <t t-foreach="state.columns" t-as="column" t-key="column">
                            <th t-esc="column"/>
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
