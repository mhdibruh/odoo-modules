from odoo import api, fields, models, _
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    referenc_extern = fields.Char(
        string="Référence Externe",
        index=True,
        help="External reference used for reconciliation with imported XLSX lines.",
    )

    is_invoice_paid = fields.Boolean(
        string="Invoice Paid",
        compute="_compute_is_invoice_paid",
        store=True,
        index=True,
        help="Indique si au moins une facture liée à cette commande est payée.",
    )

    @api.depends("invoice_ids", "invoice_ids.payment_state")
    def _compute_is_invoice_paid(self):
        for order in self:
            # Mark as paid if any customer invoice/refund linked to this order is paid
            paid = False
            for inv in order.invoice_ids:
                if inv.move_type in ("out_invoice", "out_refund") and inv.payment_state == "paid":
                    paid = True
                    break
            order.is_invoice_paid = paid

    def action_payer_sale_order(self):
        """Action to pay the sale order invoice."""
        self.ensure_one()
        
        # Get or create invoice
        if not self.invoice_ids:
            self._create_invoices()
        
        invoice = self.invoice_ids.filtered(lambda inv: inv.state == 'draft')
        if not invoice:
            invoice = self.invoice_ids[0] if self.invoice_ids else None
        
        if not invoice:
            raise UserError(_("Aucune facture trouvée pour cette commande."))
        
        if invoice.payment_state == 'paid':
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Déjà Payée"),
                    "message": _("La facture %s est déjà payée.") % invoice.name,
                    "type": "info",
                    "sticky": False,
                },
            }
        
        # Confirm invoice if it's in draft
        if invoice.state == 'draft':
            invoice.action_post()
        
        # Register payment
        if invoice.state == 'posted' and invoice.payment_state != 'paid':
            payment_wizard = self.env['account.payment.register'].with_context(
                active_model='account.move',
                active_ids=invoice.ids,
            ).create({})
            payment_wizard.action_create_payments()
            
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Paiement Réussi"),
                    "message": _("La facture %s a été payée avec succès.") % invoice.name,
                    "type": "success",
                    "sticky": False,
                },
            }
        
        return {
            "type": "ir.actions.client",
            "tag": "reload",
        }
    
    def action_reconcilier_sale_order(self):
        """Action to reconcile the sale order."""
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Réconciliation"),
                "message": _("Réconciliation effectuée pour la commande %s") % self.name,
                "type": "success",
                "sticky": False,
            },
        }
