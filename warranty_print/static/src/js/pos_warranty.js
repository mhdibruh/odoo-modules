odoo.define("warranty_print.ReceiptScreen", function (require) {
    "use strict";

    const ReceiptScreen = require("point_of_sale.ReceiptScreen");
    const Registries = require("point_of_sale.Registries");
    const { onMounted, status } = owl;

    const WarrantyReceiptScreen = (ReceiptScreen) =>
        class extends ReceiptScreen {
            setup() {
                super.setup();
                onMounted(() => {
                    // Wait for DOM to be fully rendered before injecting button
                    setTimeout(() => {
                        if (status(this) !== "mounted") return;
                        this._injectWarrantyButton();
                    }, 200);
                });
            }

            _injectWarrantyButton() {
                if (!this.el) return;

                const buttonsContainer = this.el.querySelector(".actions .buttons");
                if (!buttonsContainer) return;

                // Check if button already exists
                if (buttonsContainer.querySelector('[data-warranty-print="1"]')) return;

                // Create Print Warranty button
                const warrantyBtn = document.createElement("div");
                warrantyBtn.className = "button print";
                warrantyBtn.setAttribute("data-warranty-print", "1");
                warrantyBtn.innerHTML = `<i class="fa fa-file-pdf-o"></i> ${this.env._t("Print Warranty")}`;
                warrantyBtn.addEventListener("click", () => {
                    this.onPrintWarranty().catch((err) => {
                        console.error("Error printing warranty:", err);
                    });
                });

                // Insert after Print Receipt button
                const printReceiptBtn = buttonsContainer.querySelector(".button.print");
                if (printReceiptBtn) {
                    printReceiptBtn.parentNode.insertBefore(warrantyBtn, printReceiptBtn.nextSibling);
                } else {
                    buttonsContainer.appendChild(warrantyBtn);
                }
            }

            async onPrintWarranty() {
                const order = this.currentOrder;
                if (!order) {
                    this.showPopup("ErrorPopup", {
                        title: this.env._t("Error"),
                        body: this.env._t("No order found."),
                    });
                    return;
                }

                const orderName = order.get_name ? order.get_name() : order.name;
                if (!orderName) {
                    this.showPopup("ErrorPopup", {
                        title: this.env._t("Error"),
                        body: this.env._t("Order name not found."),
                    });
                    return;
                }

                const orderId =
                    this.env.pos.validated_orders_name_server_id_map &&
                    this.env.pos.validated_orders_name_server_id_map[orderName]
                        ? this.env.pos.validated_orders_name_server_id_map[orderName]
                        : false;

                if (!orderId) {
                    this.showPopup("ErrorPopup", {
                        title: this.env._t("Unsynced order"),
                        body: this.env._t(
                            "This order is not yet synced to server. Please wait a moment and try again."
                        ),
                    });
                    return;
                }

                // Generate PDF and trigger print dialog directly (faster, no new tab)
                const url = `/report/pdf/warranty_print.report_pos_warranty/${orderId}`;
                
                // Open PDF in new window and immediately trigger print, then close
                // This is faster than opening in a tab and works better with slow PCs
                const printWindow = window.open(url, "_blank", "width=1,height=1");
                
                if (printWindow) {
                    // Wait for PDF to load, then trigger print
                    const checkPrint = setInterval(() => {
                        try {
                            // Try to access the window - if it's ready, trigger print
                            if (printWindow.document && printWindow.document.readyState === "complete") {
                                clearInterval(checkPrint);
                                setTimeout(() => {
                                    printWindow.focus();
                                    printWindow.print();
                                    // Close window after print dialog (user can cancel/print)
                                    // Don't auto-close immediately as user might need to adjust settings
                                }, 500);
                            }
                        } catch (e) {
                            // Cross-origin or PDF viewer - try print anyway
                            clearInterval(checkPrint);
                            setTimeout(() => {
                                try {
                                    printWindow.print();
                                } catch (printErr) {
                                    console.warn("Print failed:", printErr);
                                }
                            }, 1000);
                }
                    }, 100);
                    
                    // Timeout after 10 seconds - fallback
                    setTimeout(() => {
                        clearInterval(checkPrint);
                    }, 10000);
                } else {
                    // Popup blocked - fallback to new tab
                    window.open(url, "_blank");
                }
        }
    };

    Registries.Component.extend(ReceiptScreen, WarrantyReceiptScreen);
    return ReceiptScreen;
});