odoo.define('pos_receipt_print_default.force_receipt', function (require) {
    'use strict';

    const ReceiptScreen = require('point_of_sale.ReceiptScreen');
    const Registries = require('point_of_sale.Registries');
    const { Order } = require('point_of_sale.models');

    // 1️⃣ Always mark receipt for printing when order is validated (paid)
    const PosReceiptPrintOrder = Order => class extends Order {
        export_for_printing() {
            const result = super.export_for_printing(...arguments);
            // ALWAYS ensure receipt is printed for validated/paid orders
            // This is independent of invoice status
            if (result && this.is_paid()) {
                result.receipt = true;
            }
            return result;
        }
    };

    // 2️⃣ Auto-print receipt when ReceiptScreen is shown (after order validation)
    // Simple approach: print receipt automatically on validation, not on button click
    const PosReceiptPrintReceiptScreen = ReceiptScreen => class extends ReceiptScreen {
        setup() {
            super.setup(...arguments);
            this._receiptPrinted = false;
        }

        mounted() {
            super.mounted(...arguments);
            this._tryAutoPrint();
        }

        _tryAutoPrint() {
            // Prevent multiple print attempts
            if (this._receiptPrinted) {
                return;
            }

            const order = this.props.order || this.env.pos.get_order();
            if (!order || !order.is_paid() || typeof this.print !== 'function') {
                return;
            }

            // Mark as printed to prevent multiple calls
            this._receiptPrinted = true;

            // Use requestAnimationFrame + setTimeout to ensure DOM is fully rendered
            // This prevents the "message channel closed" error
            requestAnimationFrame(() => {
                setTimeout(() => {
                    try {
                        // Double check that print function is still available and component is mounted
                        if (this.print && typeof this.print === 'function' && this.el) {
                            this.print();
                        } else {
                            // Reset flag if conditions not met
                            this._receiptPrinted = false;
                        }
                    } catch (e) {
                        console.error('Auto-print failed:', e);
                        // Reset flag on error so it can retry if needed
                        this._receiptPrinted = false;
                    }
                }, 200);
            });
        }
    };

    Registries.Model.extend(Order, PosReceiptPrintOrder);
    Registries.Component.extend(ReceiptScreen, PosReceiptPrintReceiptScreen);
});
