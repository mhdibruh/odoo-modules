/** @odoo-module **/

import {Component} from "@odoo/owl";
import {registry} from "@web/core/registry";
import {useService} from "@web/core/utils/hooks";

export class UserSimulation extends Component {
    setup() {
        this.action = useService("action");
    }
    async onClick() {
        this.action.doAction({
            type: "ir.actions.act_window",
            target: "new",
            name: this.env._t("User Simulation"),
            res_model: "user.simulation.wizard",
            views: [[false, "form"]],
        });
    }
}
UserSimulation.template = "hspl_user_simulation.UserSimulation";

export const systrayItem = {
    Component: UserSimulation,
};

registry.category("systray").add("UserSimulation", systrayItem);
