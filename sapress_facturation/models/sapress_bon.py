import base64
from io import BytesIO

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class SapressBon(models.Model):
    _name = "sapress.bon"
    _description = "Sapress Bon"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    user_id = fields.Many2one(
        "res.users",
        string="Responsable",
        default=lambda self: self.env.user,
        tracking=True,
        help="Person responsible for this bon.",
    )
    date = fields.Date(
        string="Date",
        default=lambda self: fields.Date.today(),
        tracking=True,
        help="Date of the bon.",
    )

    name = fields.Char(
        string="Référence du Bon",
        required=True,
        index=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
        tracking=True,
    )
    sale_order_ids = fields.Many2many(
        "sale.order",
        "sapress_bon_sale_order_rel",
        "bon_id",
        "sale_order_id",
        string="Sales Orders",
        help="Sales orders linked to this bon.",
    )
    xlsx_file = fields.Binary(string="XLSX File", attachment=True)
    xlsx_filename = fields.Char(string="File Name")
    xlsx_imported = fields.Boolean(
        string="XLSX Imported",
        default=False,
        tracking=True,
        help="Indicates if the XLSX file has been imported and processed.",
    )
    line_ids = fields.One2many(
        "sapress.bon.line",
        "bon_id",
        string="Imported Lines",
        help="Lines imported from the XLSX file for this bon.",
    )
    matched_line_ids = fields.One2many(
        "sapress.bon.line",
        "bon_id",
        string="Matched Lines",
        domain=[("is_matched", "=", True)],
        help="Imported XLSX lines that have a matching sale order .",
    )
    unmatched_line_ids = fields.One2many(
        "sapress.bon.line",
        "bon_id",
        string="Unmatched Lines",
        domain=[("is_matched", "=", False), ("is_duplicate", "=", False)],
        help="Imported XLSX lines that do not have any matching sale order.",
    )
    duplicate_line_ids = fields.One2many(
        "sapress.bon.line",
        "bon_id",
        string="Duplicate Lines",
        domain=[("is_duplicate", "=", True)],
        help="Imported XLSX lines where the same Référence externe appears more than once.",
    )
    matched_sale_order_ids = fields.Many2many(
        "sale.order",
        compute="_compute_matched_sale_orders",
        store=False,
        string="Matched Sales Orders",
        help="Sales orders that match the imported XLSX lines by Référence externe.",
    )
    invoice_ids = fields.Many2many(
        "account.move",
        compute="_compute_invoice_ids",
        store=False,
        string="Factures",
        help="Invoices created from the sale orders linked to this bon.",
    )
    payment_ids = fields.Many2many(
        "account.payment",
        compute="_compute_payment_ids",
        store=False,
        string="Paiements",
        help="Payments made on invoices from this bon.",
    )
    
    @api.model
    def create(self, vals):
        """Generate automatic sequence for bon reference."""
        if vals.get("name", _("New")) == _("New"):
            vals["name"] = self.env["ir.sequence"].next_by_code("sapress.bon") or _("New")
        bon = super().create(vals)
        # Log bon creation
        bon.message_post(
            body=_(
                "<b>Bon créé :</b> %s<br/>"
                "<small>Créé par %s</small>"
            ) % (bon.name, self.env.user.name),
            author_id=self.env.user.partner_id.id,
            message_type='notification',
            subtype_xmlid='mail.mt_note'
        )
        return bon
    
    @api.model
    def _update_sequence_prefix(self):
        """Update sequence prefix to FAC-SAPR/ if it's still BON."""
        sequence = self.env["ir.sequence"].search([("code", "=", "sapress.bon")], limit=1)
        if sequence and sequence.prefix != "FAC-SAPR/":
            sequence.write({"prefix": "FAC-SAPR/"})
    
    @api.depends("sale_order_ids", "sale_order_ids.invoice_ids")
    def _compute_invoice_ids(self):
        """Compute all invoices from sale orders linked to this bon."""
        for bon in self:
            invoices = self.env["account.move"]
            for sale_order in bon.sale_order_ids:
                invoices |= sale_order.invoice_ids
            bon.invoice_ids = invoices
    
    @api.depends("invoice_ids", "invoice_ids.line_ids.matched_debit_ids", "invoice_ids.line_ids.matched_credit_ids")
    def _compute_payment_ids(self):
        """Compute all payments related to invoices from this bon."""
        for bon in self:
            payments = self.env["account.payment"]
            for invoice in bon.invoice_ids:
                # Get payments from reconciled lines
                payment_lines = invoice.line_ids.filtered(
                    lambda l: l.account_id.account_type in ('asset_receivable', 'liability_payable')
                )
                for line in payment_lines:
                    # Get payments from matched debit moves
                    for matched in line.matched_debit_ids:
                        if matched.debit_move_id.payment_id:
                            payments |= matched.debit_move_id.payment_id
                    # Get payments from matched credit moves
                    for matched in line.matched_credit_ids:
                        if matched.credit_move_id.payment_id:
                            payments |= matched.credit_move_id.payment_id
            bon.payment_ids = payments
    
    def action_view_invoices(self):
        """Action to view invoices from this bon."""
        self.ensure_one()
        action = {
            'name': _('Factures'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.invoice_ids.ids)],
            'context': {'create': False},
        }
        if len(self.invoice_ids) == 1:
            action['view_mode'] = 'form'
            action['res_id'] = self.invoice_ids.id
        return action
    
    def action_view_payments(self):
        """Action to view payments from this bon."""
        self.ensure_one()
        action = {
            'name': _('Paiements'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.payment',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.payment_ids.ids)],
            'context': {'create': False},
        }
        if len(self.payment_ids) == 1:
            action['view_mode'] = 'form'
            action['res_id'] = self.payment_ids.id
        return action

    @api.depends("line_ids", "line_ids.reference_externe", "xlsx_imported")
    def _compute_matched_sale_orders(self):
        """Compute matched sales orders by comparing reference_externe from XLSX with sale orders, sorted by date desc."""
        SaleOrder = self.env["sale.order"]
        for bon in self:
            if not bon.xlsx_imported or not bon.line_ids:
                bon.matched_sale_order_ids = SaleOrder.browse()
                continue

            # Get all reference_externe values from imported lines (normalized)
            line_refs = {
                str(line.reference_externe).strip().lower()
                for line in bon.line_ids
                if line.reference_externe and str(line.reference_externe).strip()
            }

            if not line_refs:
                bon.matched_sale_order_ids = SaleOrder.browse()
                continue

            # Search for all sale orders matching any reference_externe from the XLSX
            # We need to search all sales and filter by normalized comparison
            # Get all sale orders with referenc_extern in the company
            all_sales = SaleOrder.search(
                [
                    ("referenc_extern", "!=", False),
                    ("company_id", "in", (False, bon.company_id.id)),
                ]
            )
            
            # Filter by normalized comparison (case-insensitive, trimmed)
            matched_orders = all_sales.filtered(
                lambda so: so.referenc_extern
                and str(so.referenc_extern).strip().lower() in line_refs
            )
            
            # Sort by date desc (newest first) and assign recordset directly
            bon.matched_sale_order_ids = matched_orders.sorted("date_order", reverse=True)

    @api.constrains("name")
    def _check_name_not_empty(self):
        for rec in self:
            if not rec.name or not rec.name.strip():
                # Extra safety beyond required=True to avoid bad data
                raise ValidationError(_("Bon Reference must not be empty."))

    def action_import_xlsx(self):
        """Import XLSX, create lines, and map matching sale orders.

        Flow:
        - Decode and stream-read the XLSX file (read_only) for performance.
        - Create `sapress.bon.line` records from the spreadsheet rows.
        - Collect all `Référence externe` values from the file.
        - Search and link all `sale.order` having the same `referenc_extern`.
        - Show only matched records sorted by date (newest first).
        """
        self.ensure_one()
        if not self.xlsx_file:
            raise UserError(_("Please upload an XLSX file before running the import."))

        try:
            # Import lazily so the module can load even if openpyxl is missing.
            from openpyxl import load_workbook
        except ImportError as exc:
            import sys
            python_path = sys.executable
            python_version = sys.version
            error_msg = _(
                "The Python library 'openpyxl' is required to import XLSX files.\n\n"
                "Python path: %(python_path)s\n"
                "Python version: %(python_version)s\n\n"
                "Please install openpyxl using:\n"
                "  %(python_path)s -m pip install openpyxl\n\n"
                "Or if using a virtual environment, activate it first and then install."
            ) % {
                "python_path": python_path,
                "python_version": python_version.split("\n")[0],
            }
            raise UserError(error_msg) from exc

        # Decode file content
        file_content = base64.b64decode(self.xlsx_file)
        workbook = load_workbook(filename=BytesIO(file_content), read_only=True, data_only=True)
        sheet = workbook.active

        # Expect the first row to be headers in the given order.
        header_row = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True), None)
        if not header_row:
            raise UserError(_("The XLSX file seems to be empty."))

        # Map expected columns to indices, robust against minor header changes.
        # We only strictly require 'Référence externe'; others are optional.
        normalized_headers = {
            (str(col or "")).strip().lower(): idx
            for idx, col in enumerate(header_row)
        }

        def _idx(label):
            key = label.strip().lower()
            return normalized_headers.get(key)

        ref_idx = _idx("référence externe")
        if ref_idx is None:
            # Fallback without accent, in case of file variations
            ref_idx = _idx("reference externe")
        if ref_idx is None:
            raise UserError(
                _(
                    "The XLSX file must contain a 'Référence externe' column "
                    "to be able to map with sale orders."
                )
            )

        # Indices for other columns (optional: if not present, values stay empty)
        col_indices = {
            "numero_declaration": _idx("numéro déclaration"),
            "date": _idx("date"),
            "code_expediteur": _idx("code expéditeur"),
            "expediteur": _idx("expéditeur"),
            "ville_expediteur": _idx("ville expéditeur"),
            "client_final": _idx("client final"),
            "destination": _idx("destination"),
            "gabarit": _idx("gabarit"),
            "nombre_colis": _idx("nombre de colis"),
            "valeur_declaree": _idx("valeur declaree"),
            "poids_kg": _idx("poids (en kg)"),
            "retour_fonds_oui_non": _idx("retour de fonds ( oui / non )"),
            "montant_a_retourner": _idx("montant à retourner"),
            "statut": _idx("statut"),
            "etat_envoi_retour": _idx("etat envoi /retour"),
            "etape": _idx("etape"),
            "cout_livraison": _idx("cout livraison"),
            "retour_de_fonds": _idx("retour de fonds"),
            "assurance": _idx("assurance"),
            "frais_preparation": _idx("frais de préparation"),
            "frais_ramassage": _idx("frais de ramassage"),
            "facturation_slm": _idx("facturation slm"),
            "date_traitement": _idx("date traitement"),
            "virement": _idx("virement"),
            "demande": _idx("demande"),
        }

        BonLine = self.env["sapress.bon.line"]

        # Remove previous imported lines to keep the bon consistent with the file.
        if self.line_ids:
            old_lines_count = len(self.line_ids)
            self.line_ids.unlink()
            # Log removal of old lines
            self.message_post(
                body=_(
                    "<b>Anciennes lignes supprimées :</b> %d ligne(s) supprimée(s) avant le nouvel import<br/>"
                    "<small>Par %s</small>"
                ) % (old_lines_count, self.env.user.name),
                author_id=self.env.user.partner_id.id,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )

        line_vals_list = []
        ref_values = set()

        # Iterate through all data rows (starting from row 2).
        for row in sheet.iter_rows(min_row=2, values_only=True):
            ref_value = row[ref_idx] if len(row) > ref_idx else None
            if ref_value is None or str(ref_value).strip() == "":
                # Skip rows without reference externe; they can't be matched.
                continue

            ref_str = str(ref_value).strip()
            ref_values.add(ref_str)

            def _get(name):
                idx = col_indices.get(name)
                if idx is None or idx >= len(row):
                    return False
                return row[idx]

            vals = {
                "bon_id": self.id,
                "reference_externe": ref_str,
                "numero_declaration": _get("numero_declaration"),
                "date": _get("date") or False,
                "code_expediteur": _get("code_expediteur"),
                "expediteur": _get("expediteur"),
                "ville_expediteur": _get("ville_expediteur"),
                "client_final": _get("client_final"),
                "destination": _get("destination"),
                "gabarit": _get("gabarit"),
                "nombre_colis": _get("nombre_colis") or 0,
                "valeur_declaree": _get("valeur_declaree") or 0.0,
                "poids_kg": _get("poids_kg") or 0.0,
                "retour_fonds_oui_non": _get("retour_fonds_oui_non"),
                "montant_a_retourner": _get("montant_a_retourner") or 0.0,
                "statut": _get("statut"),
                "etat_envoi_retour": _get("etat_envoi_retour"),
                "etape": _get("etape"),
                "cout_livraison": _get("cout_livraison") or 0.0,
                "retour_de_fonds": _get("retour_de_fonds") or 0.0,
                "assurance": _get("assurance") or 0.0,
                "frais_preparation": _get("frais_preparation") or 0.0,
                "frais_ramassage": _get("frais_ramassage") or 0.0,
                "facturation_slm": _get("facturation_slm") or 0.0,
                "date_traitement": _get("date_traitement") or False,
                "virement": _get("virement"),
                "demande": _get("demande"),
            }
            line_vals_list.append(vals)

        if not line_vals_list:
            raise UserError(
                _(
                    "No valid rows with 'Référence externe' were found in the XLSX file."
                )
            )

        # Bulk create imported lines for performance.
        created_lines = BonLine.create(line_vals_list)
        
        # Log file upload and import
        self.message_post(
            body=_(
                "<b>Fichier XLSX importé :</b> %s<br/>"
                "<b>Lignes importées :</b> %d ligne(s)<br/>"
                "<small>Importé par %s</small>"
            ) % (self.xlsx_filename or _("Fichier"), len(created_lines), self.env.user.name),
            author_id=self.env.user.partner_id.id,
            message_type='notification',
            subtype_xmlid='mail.mt_note'
        )
        
        # Refresh to ensure line_ids is available
        self.refresh()

        # Search for all sale orders and match by normalized reference_externe comparison
        SaleOrder = self.env["sale.order"]
        
        # Normalize XLSX references for comparison (case-insensitive, trimmed)
        normalized_xlsx_refs = {
            str(ref).strip().lower()
            for ref in ref_values
            if ref and str(ref).strip()
        }
        
        if not normalized_xlsx_refs:
            # No references to match, mark all lines as unmatched
            created_lines.write({"is_matched": False})
            self.sale_order_ids = [(6, 0, [])]
            self.xlsx_imported = True
            self.invalidate_recordset(['sale_order_ids', 'line_ids', 'xlsx_imported'])
            # Log no matches found
            self.message_post(
                body=_(
                    "<b>Import terminé - Aucune correspondance :</b><br/>"
                    "%d ligne(s) importée(s) mais aucune référence externe trouvée pour correspondance<br/>"
                    "<small>Par %s</small>"
                ) % (len(line_vals_list), self.env.user.name),
                author_id=self.env.user.partner_id.id,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Import completed"),
                    "message": _("Imported %(lines)d lines from XLSX but no 'Référence externe' values found to match.") % {"lines": len(line_vals_list)},
                    "sticky": False,
                    "type": "warning",
                },
            }
        
        # Get ALL sales and do normalized comparison (most reliable)
        all_sales = SaleOrder.search([])
        
        # Filter by normalized comparison (case-insensitive, trimmed)
        # Check reference_externe field (the actual field that contains the values)
        all_matched_orders = all_sales.filtered(
            lambda so: (
                (hasattr(so, 'reference_externe') and so.reference_externe and str(so.reference_externe).strip().lower() in normalized_xlsx_refs)
                or (so.client_order_ref and str(so.client_order_ref).strip().lower() in normalized_xlsx_refs)
                or (hasattr(so, 'referenc_extern') and so.referenc_extern and str(so.referenc_extern).strip().lower() in normalized_xlsx_refs)
            )
        )
        
        # Sort by date desc (newest first) and link all matched sale orders to this bon
        sorted_orders = all_matched_orders.sorted("date_order", reverse=True)
        self.sale_order_ids = [(6, 0, sorted_orders.ids)]
        
        # Reset matching/duplicate flags
        created_lines.write({"is_matched": False, "is_duplicate": False})

        # Mark lines as matched if their reference_externe matches any sale order
        if all_matched_orders:
            # Collect all matched references (normalized)
            order_refs = set()
            for so in all_matched_orders:
                if hasattr(so, "reference_externe") and so.reference_externe:
                    order_refs.add(str(so.reference_externe).strip().lower())
                if so.client_order_ref:
                    order_refs.add(str(so.client_order_ref).strip().lower())
                if hasattr(so, "referenc_extern") and so.referenc_extern:
                    order_refs.add(str(so.referenc_extern).strip().lower())

            # Bulk mark matched lines (safer than per-record assignment)
            matched_lines = created_lines.filtered(
                lambda l: bool(l.reference_externe)
                and str(l.reference_externe).strip().lower() in order_refs
            )
            if matched_lines:
                matched_lines.write({"is_matched": True})

        # Compute duplicates among all imported lines for this bon
        # IMPORTANT: Do this BEFORE filtering matched lines to ensure duplicates are marked
        if created_lines:
            # Group by normalized reference_externe
            ref_to_lines = {}
            for line in created_lines:
                if not line.reference_externe:
                    continue
                norm_ref = str(line.reference_externe).strip().lower()
                if not norm_ref:
                    continue
                ref_to_lines.setdefault(norm_ref, []).append(line)

            # Mark lines as duplicate when the same reference appears more than once
            # Mark ALL occurrences of duplicate references
            duplicates = self.env["sapress.bon.line"]
            for norm_ref, lines in ref_to_lines.items():
                if len(lines) > 1:
                    # Mark all lines with this duplicate reference
                    for line in lines:
                        duplicates |= line
            if duplicates:
                duplicates.write({"is_duplicate": True})
            
            # For matched lines that are duplicates, keep only the FIRST occurrence in matched_line_ids
            # by unmarking all but the first duplicate of each matched reference
            matched_duplicates = created_lines.filtered(
                lambda l: l.is_matched and l.is_duplicate
            )
            if matched_duplicates:
                # Group matched duplicates by reference
                matched_dup_by_ref = {}
                for line in matched_duplicates:
                    norm_ref = str(line.reference_externe).strip().lower()
                    matched_dup_by_ref.setdefault(norm_ref, []).append(line)
                
                # For each duplicate reference, keep only the first one matched, unmark the rest
                for norm_ref, dup_lines in matched_dup_by_ref.items():
                    # Sort by ID to get consistent first occurrence
                    sorted_dups = sorted(dup_lines, key=lambda l: l.id)
                    # Keep first one matched, unmark the rest
                    if len(sorted_dups) > 1:
                        # Convert list of records to a recordset and unmark matching for all but the first
                        rest_recordset = self.env["sapress.bon.line"].browse(
                            [l.id for l in sorted_dups[1:]]
                        )
                        rest_recordset.write({"is_matched": False})
        
        # Mark as imported to trigger computed fields and show results
        self.xlsx_imported = True
        # Invalidate to ensure view refreshes with new data
        self.invalidate_recordset(['sale_order_ids', 'line_ids', 'xlsx_imported'])
        
        # Log matching results
        matched_count = len(matched_lines) if all_matched_orders else 0
        unmatched_count = len(created_lines) - matched_count
        duplicate_count = len(duplicates) if all_matched_orders else 0
        orders_count = len(sorted_orders)
        
        self.message_post(
            body=_(
                "<b>Correspondances trouvées :</b><br/>"
                "• Lignes correspondantes : %d<br/>"
                "• Lignes non correspondantes : %d<br/>"
                "• Doublons détectés : %d<br/>"
                "• Commandes de vente liées : %d<br/>"
                "<small>Par %s</small>"
            ) % (matched_count, unmatched_count, duplicate_count, orders_count, self.env.user.name),
            author_id=self.env.user.partner_id.id,
            message_type='notification',
            subtype_xmlid='mail.mt_note'
        )
        
        # Reload the form view to show the imported data
        return {
            "type": "ir.actions.client",
            "tag": "reload",
        }
    

