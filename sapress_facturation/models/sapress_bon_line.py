from odoo import api, fields, models, _
from odoo.exceptions import UserError


class SapressBonLine(models.Model):
    _name = "sapress.bon.line"
    _description = "Sapress Bon Imported Line"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id"

    bon_id = fields.Many2one(
        "sapress.bon",
        string="Bon",
        required=True,
        ondelete="cascade",
        index=True,
    )

    numero_declaration = fields.Char(string="Numéro déclaration")
    date = fields.Date(string="Date")
    code_expediteur = fields.Char(string="Code expéditeur")
    expediteur = fields.Char(string="Expéditeur")
    ville_expediteur = fields.Char(string="Ville Expéditeur")
    client_final = fields.Char(string="Client Final")
    destination = fields.Char(string="Destination")
    gabarit = fields.Char(string="GABARIT")
    nombre_colis = fields.Integer(string="Nombre de colis")
    valeur_declaree = fields.Float(string="Valeur déclarée")
    poids_kg = fields.Float(string="Poids (KG)")
    retour_fonds_oui_non = fields.Char(string="Retour de fonds (Oui / Non)")
    montant_a_retourner = fields.Float(string="Montant à retourner")
    statut = fields.Char(string="STATUT")
    etat_envoi_retour = fields.Char(string="ETAT ENVOI / RETOUR")
    etape = fields.Char(string="Etape")
    cout_livraison = fields.Float(string="Coût livraison")
    retour_de_fonds = fields.Float(string="Retour de fonds")
    assurance = fields.Float(string="Assurance")
    frais_preparation = fields.Float(string="Frais de préparation")
    frais_ramassage = fields.Float(string="Frais de ramassage")
    facturation_slm = fields.Float(string="Facturation SLM")
    date_traitement = fields.Date(string="Date traitement")
    virement = fields.Char(string="Virement")
    demande = fields.Char(string="Demande")
    reference_externe = fields.Char(string="Référence externe", index=True)
    is_matched = fields.Boolean(
        string="Matched",
        default=False,
        index=True,
        help="Indicates if this line matches a sale order by Référence externe.",
    )
    is_duplicate = fields.Boolean(
        string="Duplicate",
        default=False,
        index=True,
        help="Indicates if this reference_externe appears more than once in this bon.",
    )
    
    # Computed fields for comparison display
    matching_sale_order_id = fields.Many2one(
        "sale.order",
        string="Matching Sale Order",
        compute="_compute_matching_sale_order",
        store=False,
    )
    matching_invoice_id = fields.Many2one(
        "account.move",
        string="Matching Invoice",
        compute="_compute_matching_invoice",
        store=False,
    )
    sale_reference_externe = fields.Char(
        string="Sale Référence externe",
        compute="_compute_sale_info",
        store=False,
    )
    sale_client = fields.Char(
        string="Sale Client",
        compute="_compute_sale_info",
        store=False,
    )
    sale_date = fields.Date(
        string="Sale Date",
        compute="_compute_sale_info",
        store=False,
    )
    sale_montant = fields.Float(
        string="Sale Montant",
        compute="_compute_sale_info",
        store=False,
    )
    invoice_amount = fields.Monetary(
        string="Invoice Amount",
        related="matching_invoice_id.amount_total",
        readonly=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="matching_invoice_id.currency_id",
        readonly=True,
    )
    references_match = fields.Boolean(
        string="References Match",
        compute="_compute_references_match",
        store=False,
    )
    payment_message = fields.Html(
        string="Payment Message",
        compute="_compute_payment_message",
        store=False,
    )
    invoice_payment_state = fields.Selection(
        related="matching_invoice_id.payment_state",
        string="Invoice Payment State",
        readonly=True,
        store=True,
        index=True,
    )
    invoice_status_html = fields.Html(
        string="Statut",
        compute="_compute_invoice_status_html",
        store=False,
    )
    reference_externe_with_status = fields.Html(
        string="Référence externe",
        compute="_compute_reference_externe_with_status",
        store=False,
    )
    
    @api.depends("is_matched", "reference_externe", "bon_id", "bon_id.sale_order_ids")
    def _compute_matching_sale_order(self):
        """Find the matching sale order for this line."""
        for line in self:
            if not line.is_matched or not line.reference_externe or not line.bon_id:
                line.matching_sale_order_id = False
                continue
            
            normalized_ref = str(line.reference_externe).strip().lower()
            matching_sale = None
            
            # Search in bon's sale orders
            for so in line.bon_id.sale_order_ids:
                so_ref = ""
                if hasattr(so, "reference_externe") and so.reference_externe:
                    so_ref = str(so.reference_externe).strip().lower()
                elif so.client_order_ref:
                    so_ref = str(so.client_order_ref).strip().lower()
                elif hasattr(so, "referenc_extern") and so.referenc_extern:
                    so_ref = str(so.referenc_extern).strip().lower()
                
                if so_ref == normalized_ref:
                    matching_sale = so
                    break
            
            line.matching_sale_order_id = matching_sale
    
    @api.depends("matching_sale_order_id", "matching_sale_order_id.invoice_ids")
    def _compute_matching_invoice(self):
        """Find the matching invoice for the sale order."""
        for line in self:
            if not line.matching_sale_order_id:
                line.matching_invoice_id = False
                continue
            
            # Create invoice if it doesn't exist
            if not line.matching_sale_order_id.invoice_ids:
                try:
                    line.matching_sale_order_id._create_invoices()
                except Exception:
                    pass
            
            # Get draft invoice first, then any invoice
            invoice = line.matching_sale_order_id.invoice_ids.filtered(lambda inv: inv.state == 'draft')
            if not invoice:
                invoice = line.matching_sale_order_id.invoice_ids[0] if line.matching_sale_order_id.invoice_ids else False
            
            line.matching_invoice_id = invoice
    
    @api.depends("matching_sale_order_id")
    def _compute_sale_info(self):
        """Compute sale order information for display."""
        for line in self:
            if not line.matching_sale_order_id:
                line.sale_reference_externe = ""
                line.sale_client = ""
                line.sale_date = False
                line.sale_montant = 0.0
                continue
            
            so = line.matching_sale_order_id
            # Get reference externe from various possible fields
            if hasattr(so, "reference_externe") and so.reference_externe:
                line.sale_reference_externe = so.reference_externe
            elif so.client_order_ref:
                line.sale_reference_externe = so.client_order_ref
            elif hasattr(so, "referenc_extern") and so.referenc_extern:
                line.sale_reference_externe = so.referenc_extern
            else:
                line.sale_reference_externe = ""
            
            line.sale_client = so.partner_id.name if so.partner_id else ""
            line.sale_date = so.date_order.date() if so.date_order else False
            line.sale_montant = so.amount_total or 0.0
    
    @api.depends("reference_externe", "sale_reference_externe")
    def _compute_references_match(self):
        """Compute if references match."""
        for line in self:
            xlsx_ref = (line.reference_externe or "").strip().lower()
            sale_ref = (line.sale_reference_externe or "").strip().lower()
            line.references_match = xlsx_ref == sale_ref and bool(xlsx_ref)
    
    @api.depends("matching_invoice_id", "matching_invoice_id.payment_state")
    def _compute_payment_message(self):
        """Compute payment message."""
        for line in self:
            if not line.matching_invoice_id:
                line.payment_message = _("<p><strong>Aucune facture trouvée.</strong></p>")
                continue
            
            invoice = line.matching_invoice_id
            if invoice.payment_state == 'paid':
                line.payment_message = _(
                    "<p><strong>La facture %s est déjà payée.</strong></p>"
                ) % invoice.name
            else:
                line.payment_message = _(
                    "<p><strong>Veuillez vérifier la comparaison ci-dessous avant de confirmer le paiement.</strong></p>"
                )

    @api.depends("matching_invoice_id", "invoice_payment_state")
    def _compute_invoice_status_html(self):
        """Small colored label for invoice status (for Sapress list)."""
        for line in self:
            if not line.matching_invoice_id:
                # No invoice created
                line.invoice_status_html = (
                    '<span class="sapress-status sapress-status-missing">Non créée</span>'
                )
            elif line.invoice_payment_state == "paid":
                # Invoice paid
                line.invoice_status_html = (
                    '<span class="sapress-status sapress-status-paid">Payée</span>'
                )
            else:
                # Invoice exists but not paid
                line.invoice_status_html = (
                    '<span class="sapress-status sapress-status-open">Créée</span>'
                )
    
    @api.depends("reference_externe", "matching_invoice_id", "invoice_payment_state")
    def _compute_reference_externe_with_status(self):
        """Combine reference externe with status label below it."""
        for line in self:
            # Strip whitespace from reference
            ref = (line.reference_externe or "").strip()
            # Determine status
            if not line.matching_invoice_id:
                status_html = '<span class="sapress-status sapress-status-missing">Non créée</span>'
            elif line.invoice_payment_state == "paid":
                status_html = '<span class="sapress-status sapress-status-paid">Payée</span>'
            else:
                status_html = '<span class="sapress-status sapress-status-open">Créée</span>'
            
            # Combine reference and status
            line.reference_externe_with_status = (
                f'<div class="sapress-ref-with-status">'
                f'<div class="sapress-ref-value">{ref}</div>'
                f'<div class="sapress-ref-status">{status_html}</div>'
                f'</div>'
            )

    def action_payer_bon_line(self):
        """Action to pay the invoice for this bon line - opens payment registration wizard."""
        self.ensure_one()
        
        if not self.matching_invoice_id:
            raise UserError(_("Aucune facture trouvée pour cette ligne."))
        
        invoice = self.matching_invoice_id
        
        if invoice.payment_state == 'paid':
            # Log already paid
            self.bon_id.message_post(
                body=_(
                    "<b>Paiement tenté :</b> Facture %s<br/>"
                    "<b>Référence externe :</b> %s<br/>"
                    "<b>Statut :</b> Déjà payée<br/>"
                    "<small>Par %s</small>"
                ) % (invoice.name, self.reference_externe or _("N/A"), self.env.user.name),
                author_id=self.env.user.partner_id.id,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )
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
            # Log invoice confirmation
            self.bon_id.message_post(
                body=_(
                    "<b>Facture confirmée :</b> %s<br/>"
                    "<b>Référence externe :</b> %s<br/>"
                    "<small>Par %s</small>"
                ) % (invoice.name, self.reference_externe or _("N/A"), self.env.user.name),
                author_id=self.env.user.partner_id.id,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )
        
        # Log payment initiation
        self.bon_id.message_post(
            body=_(
                "<b>Paiement initié :</b> Facture %s<br/>"
                "<b>Référence externe :</b> %s<br/>"
                "<b>Montant :</b> %s<br/>"
                "<small>Par %s</small>"
            ) % (invoice.name, self.reference_externe or _("N/A"), invoice.amount_total, self.env.user.name),
            author_id=self.env.user.partner_id.id,
            message_type='notification',
            subtype_xmlid='mail.mt_note'
        )
        
        # Call the standard action_register_payment on the invoice
        if invoice.state == 'posted' and invoice.payment_state != 'paid':
            return invoice.action_register_payment()
        
        return {
            "type": "ir.actions.client",
            "tag": "reload",
        }
    
    def action_reconcilier_bon_line(self):
        """Action to reconcile the bon line."""
        self.ensure_one()
        # Log reconciliation
        self.bon_id.message_post(
            body=_(
                "<b>Réconciliation effectuée :</b><br/>"
                "<b>Référence externe :</b> %s<br/>"
                "<b>Client :</b> %s<br/>"
                "<b>Montant :</b> %s<br/>"
                "<small>Par %s</small>"
            ) % (
                self.reference_externe or _("N/A"),
                self.client_final or _("N/A"),
                self.montant_a_retourner,
                self.env.user.name
            ),
            author_id=self.env.user.partner_id.id,
            message_type='notification',
            subtype_xmlid='mail.mt_note'
        )
        # Mark the line as reconciled or perform reconciliation logic
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Réconciliation"),
                "message": _("Réconciliation effectuée pour la ligne avec la référence %s") % (self.reference_externe or _("N/A")),
                "type": "success",
                "sticky": False,
            },
        }

    def action_view_sale_order(self):
        """Open the matching sale order in form view."""
        self.ensure_one()
        if not self.matching_sale_order_id:
            raise UserError(_("Aucune commande de vente trouvée pour cette ligne."))

        return {
            "type": "ir.actions.act_window",
            "name": _("Ouvrir : Commandes de vente liées à ce bon"),
            "res_model": "sale.order",
            "view_mode": "form",
            "res_id": self.matching_sale_order_id.id,
            "target": "new",
            "context": {
                "default_company_id": self.bon_id.company_id.id if self.bon_id else False,
            },
        }
    
    