/** @odoo-module **/

import { Component, onMounted, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

/**
 * Pricelist Control Widget
 * Shows active pricelists, promotions, ending soon, and conflicts
 */
export class PricelistControlWidget extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            pricelists: [],
            promotions: [],
            endingSoon: [],
            conflicts: [],
        });

        onMounted(() => {
            this.loadPricelists();
        });
    }

    async loadPricelists() {
        this.state.loading = true;
        try {
            const result = await this.rpc("/dashboard/get_pricelist_data");
            if (result.success) {
                this.state.pricelists = result.data.pricelists || [];
                this.state.promotions = result.data.promotions || [];
                this.state.endingSoon = result.data.ending_soon || [];
                this.state.conflicts = result.data.conflicts || [];
            } else {
                console.error("Error loading pricelist data:", result.error);
            }
        } catch (error) {
            console.error("RPC Error loading pricelist data:", error);
        } finally {
            this.state.loading = false;
        }
    }

    async openPricelist(pricelistId) {
        await this.action.doAction({
            type: 'ir.actions.act_window',
            res_model: 'product.pricelist',
            res_id: pricelistId,
            views: [[false, 'form']],
            target: 'current',
        });
    }

    async disablePromotion(promotionId) {
        if (confirm("Are you sure you want to disable this promotion?")) {
            try {
                const result = await this.rpc("/dashboard/pricelist_action", {
                    action_type: 'disable_promotion',
                    promotion_id: promotionId,
                });
                if (result.success) {
                    this.loadPricelists(); // Refresh
                } else {
                    console.error("Error disabling promotion:", result.error);
                }
            } catch (error) {
                console.error("RPC Error disabling promotion:", error);
            }
        }
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

PricelistControlWidget.template = xml`
    <div class="ult_pricelist_control_widget">
        <div class="ult_widget_header">
            <h2>Pricelist Control</h2>
            <button class="btn btn-sm btn-info" t-on-click="loadPricelists">
                Refresh
            </button>
        </div>

        <div class="ult_pricelist_content" t-if="!state.loading">
            <!-- Active Pricelists -->
            <div class="ult_pricelist_section" t-if="state.pricelists.length > 0">
                <h3>Active Pricelists</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Name</th>
                                <th>Type</th>
                                <th>Items</th>
                                <th>Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.pricelists" t-as="pricelist" t-key="pricelist.id">
                                <tr>
                                    <td t-esc="pricelist.name || 'N/A'"/>
                                    <td t-esc="pricelist.type || 'Standard'"/>
                                    <td t-esc="pricelist.item_count || 0"/>
                                    <td>
                                        <span class="badge badge-success" t-if="pricelist.active">Active</span>
                                        <span class="badge badge-secondary" t-else="">Inactive</span>
                                    </td>
                                    <td>
                                        <button class="btn btn-xs btn-link" 
                                                t-on-click="() => this.openPricelist(pricelist.id)">
                                            View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Running Promotions -->
            <div class="ult_pricelist_section" t-if="state.promotions.length > 0">
                <h3>Running Promotions</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Name</th>
                                <th>Pricelist</th>
                                <th>Discount</th>
                                <th>Start Date</th>
                                <th>End Date</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.promotions" t-as="promo" t-key="promo.id">
                                <tr>
                                    <td t-esc="promo.name || 'N/A'"/>
                                    <td t-esc="promo.pricelist_name || 'N/A'"/>
                                    <td t-esc="DashboardUtils.formatNumber(promo.discount || 0, 2) + '%'"/>
                                    <td t-esc="promo.start_date || 'N/A'"/>
                                    <td t-esc="promo.end_date || 'N/A'"/>
                                    <td>
                                        <button class="btn btn-xs btn-link" 
                                                t-on-click="() => this.openPricelist(promo.pricelist_id)">
                                            View
                                        </button>
                                        <button class="btn btn-xs btn-danger" 
                                                t-on-click="() => this.disablePromotion(promo.id)">
                                            Disable
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Ending Soon -->
            <div class="ult_pricelist_section" t-if="state.endingSoon.length > 0">
                <h3>Promotions Ending Soon</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Name</th>
                                <th>Pricelist</th>
                                <th>End Date</th>
                                <th>Days Left</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.endingSoon" t-as="promo" t-key="promo.id">
                                <tr class="text-warning">
                                    <td t-esc="promo.name || 'N/A'"/>
                                    <td t-esc="promo.pricelist_name || 'N/A'"/>
                                    <td t-esc="promo.end_date || 'N/A'"/>
                                    <td t-esc="promo.days_left || 0"/>
                                    <td>
                                        <button class="btn btn-xs btn-link" 
                                                t-on-click="() => this.openPricelist(promo.pricelist_id)">
                                            View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Conflicts -->
            <div class="ult_pricelist_section" t-if="state.conflicts.length > 0">
                <h3>Conflicting Rules</h3>
                <div class="ult_table_container">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Product</th>
                                <th>Pricelist 1</th>
                                <th>Pricelist 2</th>
                                <th>Conflict Type</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.conflicts" t-as="conflict" t-key="conflict.id">
                                <tr class="text-danger">
                                    <td t-esc="conflict.product_name || 'N/A'"/>
                                    <td t-esc="conflict.pricelist1_name || 'N/A'"/>
                                    <td t-esc="conflict.pricelist2_name || 'N/A'"/>
                                    <td t-esc="conflict.conflict_type || 'Overlap'"/>
                                    <td>
                                        <button class="btn btn-xs btn-link" 
                                                t-on-click="() => this.openPricelist(conflict.pricelist1_id)">
                                            View 1
                                        </button>
                                        <button class="btn btn-xs btn-link" 
                                                t-on-click="() => this.openPricelist(conflict.pricelist2_id)">
                                            View 2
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
            Loading pricelist data...
        </div>

        <!-- Empty State -->
        <div class="ult_dashboard_empty" t-if="!state.loading and state.pricelists.length === 0 and state.promotions.length === 0">
            No pricelist data available
        </div>
    </div>
`;

PricelistControlWidget.components = {};
PricelistControlWidget.props = {};

