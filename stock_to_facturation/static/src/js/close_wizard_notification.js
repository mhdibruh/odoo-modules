/** @odoo-module **/

import { registry } from "@web/core/registry";

/**
 * Client action that closes the wizard and displays a notification
 */
registry.category("actions").add("close_wizard_and_notify", async (env, action) => {
    const { title, message, type, sticky } = action.params || {};
    
    // Get services
    const notification = env.services.notification;
    const dialog = env.services.dialog;
    
    // Display notification
    if (notification && notification.add) {
        notification.add(message || "", {
            title: title || "",
            type: type || "info",
            sticky: sticky === true, // Only sticky if explicitly true
        });
    }
    
    // Close the dialog - try multiple methods
    if (dialog) {
        if (typeof dialog.close === "function") {
            dialog.close();
        } else if (typeof dialog.closeAll === "function") {
            dialog.closeAll();
        }
    }
    
    // Return action to close window as fallback
    return {
        type: "ir.actions.act_window_close",
    };
});
