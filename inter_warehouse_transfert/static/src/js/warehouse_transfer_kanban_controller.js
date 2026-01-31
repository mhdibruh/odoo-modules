/** @odoo-module **/

import { kanbanView } from "@web/views/kanban/kanban_view";
import { KanbanController } from "@web/views/kanban/kanban_controller";
import { registry } from "@web/core/registry";

export class WarehouseTransferKanbanController extends KanbanController {
    /**
     * Override to handle warehouse kanban card clicks
     * When clicking on a warehouse, open the transfer list filtered by warehouse
     */
    async openRecord(record) {
        if (this.props.resModel === 'stock.warehouse' && record.resId) {
            // Call the server action to view transfers
            const action = await this.env.services.orm.call(
                'stock.warehouse',
                'action_view_transfers',
                [[record.resId]]
            );
            if (action) {
                await this.env.services.action.doAction(action);
                return;
            }
        }
        return super.openRecord(...arguments);
    }
}

WarehouseTransferKanbanController.template = KanbanController.template;

registry.category("views").add("warehouse_transfer_kanban", {
    ...kanbanView,
    Controller: WarehouseTransferKanbanController,
});

