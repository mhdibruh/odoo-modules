/** @odoo-module **/

import { Component, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

/**
 * Quick Actions Panel Component
 * Provides quick create buttons for common actions (Order, Product, Invoice, etc.)
 */
export class QuickActionsPanel extends Component {
    setup() {
        this.action = useService("action");
        this.orm = useService("orm");
        
        this.state = useState({
            isExpanded: false,
        });
    }

    /**
     * Quick actions available
     */
    getQuickActions() {
        return [
            {
                id: 'sale_order',
                label: 'Nouvelle Commande',
                icon: 'fa-file-invoice-dollar',
                color: 'primary',
                model: 'sale.order',
                action: {
                    type: 'ir.actions.act_window',
                    name: 'Nouvelle Commande',
                    res_model: 'sale.order',
                    views: [[false, 'form']],
                    target: 'current',
                    context: { default_state: 'draft' },
                }
            },
            {
                id: 'product',
                label: 'Nouveau Produit',
                icon: 'fa-box',
                color: 'success',
                model: 'product.product',
                action: {
                    type: 'ir.actions.act_window',
                    name: 'Nouveau Produit',
                    res_model: 'product.product',
                    views: [[false, 'form']],
                    target: 'current',
                }
            },
            {
                id: 'invoice',
                label: 'Nouvelle Facture',
                icon: 'fa-file-invoice',
                color: 'info',
                model: 'account.move',
                action: {
                    type: 'ir.actions.act_window',
                    name: 'Nouvelle Facture',
                    res_model: 'account.move',
                    views: [[false, 'form']],
                    target: 'current',
                    context: { default_move_type: 'out_invoice' },
                }
            },
            {
                id: 'customer',
                label: 'Nouveau Client',
                icon: 'fa-user',
                color: 'warning',
                model: 'res.partner',
                action: {
                    type: 'ir.actions.act_window',
                    name: 'Nouveau Client',
                    res_model: 'res.partner',
                    views: [[false, 'form']],
                    target: 'current',
                    context: { default_is_company: false, default_customer_rank: 1 },
                }
            },
            {
                id: 'purchase_order',
                label: 'Nouvel Achat',
                icon: 'fa-shopping-cart',
                color: 'secondary',
                model: 'purchase.order',
                action: {
                    type: 'ir.actions.act_window',
                    name: 'Nouvel Achat',
                    res_model: 'purchase.order',
                    views: [[false, 'form']],
                    target: 'current',
                }
            },
            {
                id: 'pos_session',
                label: 'Nouvelle Session POS',
                icon: 'fa-cash-register',
                color: 'danger',
                model: 'pos.session',
                action: {
                    type: 'ir.actions.act_window',
                    name: 'Nouvelle Session POS',
                    res_model: 'pos.session',
                    views: [[false, 'form']],
                    target: 'current',
                }
            },
        ];
    }

    /**
     * Handle quick action click
     */
    async handleQuickAction(actionConfig) {
        try {
            // Check if model exists before opening
            const modelExists = await this.checkModelExists(actionConfig.model);
            if (!modelExists) {
                // Silently skip if model doesn't exist
                return;
            }
            
            await this.action.doAction(actionConfig.action);
        } catch (error) {
            // Silently fail - some models might not be available
        }
    }

    /**
     * Check if model exists in the system
     */
    async checkModelExists(modelName) {
        try {
            await this.orm.searchCount(modelName, [], { limit: 1 });
            return true;
        } catch (error) {
            return false;
        }
    }

    /**
     * Toggle panel expansion
     */
    togglePanel() {
        this.state.isExpanded = !this.state.isExpanded;
    }

    /**
     * Get color class for button
     */
    getColorClass(color) {
        const colorMap = {
            'primary': 'btn-primary',
            'success': 'btn-success',
            'info': 'btn-info',
            'warning': 'btn-warning',
            'danger': 'btn-danger',
            'secondary': 'btn-secondary',
        };
        return colorMap[color] || 'btn-primary';
    }
}

QuickActionsPanel.template = xml`
    <div class="ult_quick_actions_panel">
        <button 
            class="ult_quick_actions_toggle"
            t-on-click="togglePanel"
            t-att-class="state.isExpanded ? 'active' : ''">
            <i class="fa fa-plus-circle"></i>
            <span class="ult_quick_actions_label">Actions Rapides</span>
            <i class="fa" t-att-class="state.isExpanded ? 'fa-chevron-up' : 'fa-chevron-down'"></i>
        </button>
        
        <div class="ult_quick_actions_grid" t-if="state.isExpanded">
            <t t-foreach="getQuickActions()" t-as="action" t-key="action.id">
                <button 
                    class="ult_quick_action_btn"
                    t-att-class="getColorClass(action.color)"
                    t-on-click="() => this.handleQuickAction(action)"
                    title="action.label">
                    <i class="fa" t-att-class="action.icon"></i>
                    <span t-esc="action.label"/>
                </button>
            </t>
        </div>
    </div>
`;

QuickActionsPanel.props = {};

