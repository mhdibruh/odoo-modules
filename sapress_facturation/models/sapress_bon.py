import base64
from io import BytesIO
from dateutil.relativedelta import relativedelta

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
    unique_matched_sale_order_ids = fields.Many2many(
        "sale.order",
        compute="_compute_unique_matched_sale_orders",
        store=False,
        string="Unique Matched Sales Orders",
        help="Sales orders that match the imported XLSX lines, showing only one per reference_externe (to align with Sapress table).",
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

    @api.depends("matched_line_ids", "matched_line_ids.reference_externe", "matched_sale_order_ids", "sale_order_ids")
    def _compute_unique_matched_sale_orders(self):
        """Compute unique matched sales orders (one per reference_externe) to align with Sapress table.
        
        This ensures the Vente table shows only one sale order per reference_externe,
        matching the Sapress table which shows only the first occurrence of each reference.
        """
        for bon in self:
            # Use sale_order_ids instead of matched_sale_order_ids for more reliable access
            if not bon.sale_order_ids:
                bon.unique_matched_sale_order_ids = self.env["sale.order"].browse()
                continue
            
            # Get unique references from matched_line_ids (same as what appears in Sapress table)
            sapress_refs = set()
            if bon.matched_line_ids:
                for line in bon.matched_line_ids:
                    if line.reference_externe:
                        ref = str(line.reference_externe).strip().lower()
                        if ref:
                            sapress_refs.add(ref)
            
            if not sapress_refs:
                # If no matched_line_ids, use all sale_order_ids but still deduplicate
                sapress_refs = None  # Will match all references
            
            # Group by reference_externe and take the first (newest) one for each reference
            unique_orders = self.env["sale.order"]
            seen_refs = set()
            
            # Sort matched orders by date desc to get newest first
            sorted_orders = bon.sale_order_ids.sorted("date_order", reverse=True)
            
            for so in sorted_orders:
                # Get the reference_externe value (from external_reference module)
                so_ref = None
                if so.reference_externe:
                    so_ref = str(so.reference_externe).strip().lower()
                elif so.client_order_ref:
                    so_ref = str(so.client_order_ref).strip().lower()
                
                if not so_ref:
                    continue
                
                # Only include if this reference is in the Sapress table (or all if sapress_refs is None)
                # and we haven't seen it yet
                if (sapress_refs is None or so_ref in sapress_refs) and so_ref not in seen_refs:
                    unique_orders |= so
                    seen_refs.add(so_ref)
            
            # Sort by reference_externe to match Sapress table order
            # Create a list of tuples (ref, order) for sorting
            orders_with_refs = []
            for so in unique_orders:
                so_ref = None
                if so.reference_externe:
                    so_ref = str(so.reference_externe).strip().lower()
                elif so.client_order_ref:
                    so_ref = str(so.client_order_ref).strip().lower()
                orders_with_refs.append((so_ref or '', so))
            
            # Sort by reference and extract orders
            orders_with_refs.sort(key=lambda x: x[0])
            bon.unique_matched_sale_order_ids = self.env["sale.order"].browse([so.id for _, so in orders_with_refs])
    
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
            # Get all sale orders with reference_externe in the company
            # Filter by date: from 2 months before bon date to bon date
            bon_date = bon.date or fields.Date.today()
            date_from = bon_date - relativedelta(months=2)
            date_to = bon_date
            
            all_sales = SaleOrder.search(
                [
                    ("reference_externe", "!=", False),
                    ("company_id", "in", (False, bon.company_id.id)),
                    ("date_order", ">=", date_from),
                    ("date_order", "<=", date_to),
                ]
            )
            
            # Filter by normalized comparison (case-insensitive, trimmed)
            matched_orders = all_sales.filtered(
                lambda so: so.reference_externe
                and str(so.reference_externe).strip().lower() in line_refs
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
        - Search and link all `sale.order` having the same `reference_externe`.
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
        try:
            file_content = base64.b64decode(self.xlsx_file)
        except Exception as e:
            raise UserError(_("Error decoding the uploaded file. Please ensure the file is valid. Error: %s") % str(e))
        
        # Validate that the file is not empty
        if not file_content:
            raise UserError(_("The uploaded file appears to be empty. Please upload a valid XLSX file."))
        
        # Validate that the file starts with XLSX signature (PK header for zip files)
        # XLSX files are zip archives, so they should start with PK (0x50 0x4B)
        if len(file_content) < 4 or file_content[:2] != b'PK':
            raise UserError(_(
                "The uploaded file does not appear to be a valid XLSX file. "
                "XLSX files must be Microsoft Excel files (.xlsx format). "
                "Please ensure you are uploading a valid Excel file."
            ))
        
        # Try to load the workbook
        try:
            workbook = load_workbook(filename=BytesIO(file_content), read_only=True, data_only=True)
        except Exception as e:
            error_msg = _(
                "Error reading the XLSX file. The file may be corrupted or not a valid Excel file.\n\n"
                "Error details: %(error)s\n\n"
                "Please ensure:\n"
                "- The file is a valid .xlsx file (not .xls or other format)\n"
                "- The file is not corrupted\n"
                "- The file is not password protected"
            ) % {"error": str(e)}
            raise UserError(error_msg) from e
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
        
        # Create attachment for the uploaded XLSX file to display in chatter
        attachment = None
        if self.xlsx_file:
            # Create a new attachment for the chatter message
            attachment = self.env['ir.attachment'].create({
                'name': self.xlsx_filename or 'imported_file.xlsx',
                'type': 'binary',
                'datas': self.xlsx_file,
                'res_model': 'mail.message',
                'res_id': 0,  # Will be updated when message is created
                'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            })
        
        # Log file upload and import with attachment
        message_body = _(
            "<b>Fichier XLSX importé :</b> %s<br/>"
            "<b>Lignes importées :</b> %d ligne(s)<br/>"
            "<small>Importé par %s</small>"
        ) % (self.xlsx_filename or _("Fichier"), len(created_lines), self.env.user.name)
        
        # Post message with attachment
        message = self.message_post(
            body=message_body,
            author_id=self.env.user.partner_id.id,
            message_type='notification',
            subtype_xmlid='mail.mt_note',
            attachment_ids=[attachment.id] if attachment else []
        )
        
        # Update attachment res_id to link it to the message
        if attachment:
            attachment.write({
                'res_model': 'mail.message',
                'res_id': message.id,
            })
        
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
        
        # Get sales within date range: from 2 months before bon date to bon date
        # This optimizes the search by limiting to relevant period
        bon_date = self.date or fields.Date.today()
        date_from = bon_date - relativedelta(months=2)
        date_to = bon_date
        
        # Search sale orders within the date range for optimization
        # Only check orders from 2 months before bon creation date to bon creation date
        all_sales = SaleOrder.search([
            ("date_order", ">=", date_from),
            ("date_order", "<=", date_to),
        ])
        
        # Log the date range used for optimization
        self.message_post(
            body=_(
                "<b>Recherche de correspondances :</b><br/>"
                "• Période : du %s au %s<br/>"
                "• Nombre de commandes de vente dans la période : %d<br/>"
                "<small>Optimisation : recherche limitée aux 2 derniers mois</small>"
            ) % (date_from.strftime('%d/%m/%Y'), date_to.strftime('%d/%m/%Y'), len(all_sales)),
            author_id=self.env.user.partner_id.id,
            message_type='notification',
            subtype_xmlid='mail.mt_note'
        )
        
        # Filter by normalized comparison (case-insensitive, trimmed)
        # Check reference_externe field (the actual field that contains the values)
        all_matched_orders = all_sales.filtered(
            lambda so: (
                (so.reference_externe and str(so.reference_externe).strip().lower() in normalized_xlsx_refs)
                or (so.client_order_ref and str(so.client_order_ref).strip().lower() in normalized_xlsx_refs)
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
                if so.reference_externe:
                    order_refs.add(str(so.reference_externe).strip().lower())
                if so.client_order_ref:
                    order_refs.add(str(so.client_order_ref).strip().lower())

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
    
    def action_create_all_invoices(self):
        """Create invoices for all sale orders that don't have invoices yet, using XLSX amounts."""
        self.ensure_one()
        
        if not self.xlsx_imported:
            raise UserError(_("Veuillez d'abord importer le fichier XLSX."))
        
        if not self.sale_order_ids:
            raise UserError(_("Aucune commande de vente trouvée pour ce bon."))
        
        # Find all sale orders without invoices
        sale_orders_without_invoices = self.sale_order_ids.filtered(
            lambda so: not so.invoice_ids
        )
        
        if not sale_orders_without_invoices:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Aucune facture à créer"),
                    "message": _("Toutes les commandes de vente ont déjà des factures."),
                    "type": "info",
                    "sticky": False,
                },
            }
        
        created_count = 0
        errors = []
        
        # Create invoice for each sale order
        for sale_order in sale_orders_without_invoices:
            try:
                # Find the matching bon line for this sale order
                matching_line = None
                so_ref = None
                if sale_order.reference_externe:
                    so_ref = str(sale_order.reference_externe).strip().lower()
                elif sale_order.client_order_ref:
                    so_ref = str(sale_order.client_order_ref).strip().lower()
                
                if so_ref:
                    # Find the first matched line with this reference
                    matching_line = self.line_ids.filtered(
                        lambda l: l.is_matched 
                        and l.reference_externe 
                        and str(l.reference_externe).strip().lower() == so_ref
                        and l.matching_sale_order_id.id == sale_order.id
                    )
                    if matching_line:
                        matching_line = matching_line[0]  # Take first match
                
                if not matching_line:
                    errors.append(_("Aucune ligne XLSX correspondante trouvée pour %s") % sale_order.name)
                    continue
                
                if not matching_line.montant_a_retourner or matching_line.montant_a_retourner <= 0:
                    errors.append(_("Le montant à retourner est invalide pour %s") % sale_order.name)
                    continue
                
                # Check if invoice already exists to avoid duplicates
                if sale_order.invoice_ids:
                    # Skip if invoice already exists
                    continue
                
                # Create invoice manually to bypass delivery check
                xlsx_amount = matching_line.montant_a_retourner
                
                # Prepare invoice values from sale order
                invoice_vals = sale_order._prepare_invoice()
                invoice_vals.update({
                    'move_type': 'out_invoice',
                    'invoice_origin': sale_order.name,
                    'invoice_user_id': sale_order.user_id.id,
                })
                
                # Create invoice
                invoice = self.env['account.move'].create(invoice_vals)
                
                # Copy sale order lines to invoice lines using _prepare_invoice_line
                for order_line in sale_order.order_line:
                    # Use the sale order's method to prepare invoice line
                    invoice_line_vals = order_line._prepare_invoice_line()
                    invoice_line_vals['move_id'] = invoice.id
                    # Force quantity to be the ordered quantity (bypass delivery check)
                    invoice_line_vals['quantity'] = order_line.product_uom_qty
                    self.env['account.move.line'].create(invoice_line_vals)
                
                # Link invoice to sale order
                sale_order.write({'invoice_ids': [(4, invoice.id)]})
                
                # Calculate the ratio to adjust prices proportionally to match XLSX amount
                original_total = sale_order.amount_total or 1.0
                price_ratio = xlsx_amount / original_total if original_total > 0 else 1.0
                
                # Adjust all invoice line prices proportionally
                if invoice.invoice_line_ids:
                    for line in invoice.invoice_line_ids:
                        original_line_total = line.price_unit * line.quantity
                        if original_line_total > 0:
                            new_line_total = original_line_total * price_ratio
                            line.write({
                                'price_unit': new_line_total / line.quantity if line.quantity > 0 else new_line_total,
                            })
                
                # Recompute invoice totals
                invoice._compute_amount()
                
                # Fine-tune to ensure the invoice total (including taxes) matches the XLSX amount exactly
                # The issue is that taxes are recalculated after price adjustments, so we need to account for that
                if abs(invoice.amount_total - xlsx_amount) > 0.01:
                    difference = xlsx_amount - invoice.amount_total
                    if invoice.invoice_line_ids:
                        first_line = invoice.invoice_line_ids[0]
                        
                        # Calculate the effective tax rate for this line
                        # If the line has taxes, we need to adjust the base price accounting for taxes
                        if first_line.tax_ids and first_line.quantity > 0:
                            # Get the average tax rate
                            tax_amount_total = sum(first_line.tax_ids.mapped('amount'))
                            tax_rate = tax_amount_total / 100.0
                            
                            # The difference in total needs to be converted to a base price difference
                            # If total = base * (1 + tax_rate), then base = total / (1 + tax_rate)
                            # So base_adjustment = total_difference / (1 + tax_rate)
                            base_adjustment = difference / (1.0 + tax_rate)
                            price_adjustment = base_adjustment / first_line.quantity
                        else:
                            # No taxes or zero quantity, direct adjustment
                            price_adjustment = difference / first_line.quantity if first_line.quantity > 0 else difference
                        
                        # Apply the adjustment
                        first_line.write({'price_unit': first_line.price_unit + price_adjustment})
                        invoice._compute_amount()
                        
                        # If still not matching after tax-aware adjustment, make a final direct adjustment
                        if abs(invoice.amount_total - xlsx_amount) > 0.01:
                            final_difference = xlsx_amount - invoice.amount_total
                            # Direct adjustment to price_unit (this will affect taxes, but we need exact match)
                            final_price_adjustment = final_difference / first_line.quantity if first_line.quantity > 0 else final_difference
                            first_line.write({'price_unit': first_line.price_unit + final_price_adjustment})
                            invoice._compute_amount()
                
                created_count += 1
                
            except Exception as e:
                errors.append(_("Erreur pour %s: %s") % (sale_order.name, str(e)))
        
        # Log results
        if created_count > 0:
            self.message_post(
                body=_(
                    "<b>Factures créées en masse :</b> %d facture(s) créée(s)<br/>"
                    "<small>Par %s</small>"
                ) % (created_count, self.env.user.name),
                author_id=self.env.user.partner_id.id,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )
        
        if errors:
            error_msg = _("Erreurs rencontrées :\n%s") % "\n".join(errors)
            self.message_post(
                body=_("<b>Erreurs lors de la création des factures :</b><br/>%s") % error_msg,
                author_id=self.env.user.partner_id.id,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )
        
        # Reload the page to show updated state (invoice creation is logged in chatter)
        return {
            "type": "ir.actions.client",
            "tag": "reload",
        }
    
    def action_pay_all_invoices(self):
        """Pay all unpaid invoices from this bon."""
        self.ensure_one()
        
        if not self.invoice_ids:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Aucune facture"),
                    "message": _("Aucune facture trouvée pour ce bon."),
                    "type": "info",
                    "sticky": False,
                },
            }
        
        # Find all unpaid invoices (only customer invoices/refunds)
        unpaid_invoices = self.invoice_ids.filtered(
            lambda inv: inv.move_type in ('out_invoice', 'out_refund') 
            and inv.payment_state != 'paid'
        )
        
        if not unpaid_invoices:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Toutes les factures sont payées"),
                    "message": _("Toutes les factures de ce bon sont déjà payées."),
                    "type": "info",
                    "sticky": False,
                },
            }
        
        paid_count = 0
        errors = []
        
        # Process each unpaid invoice
        for invoice in unpaid_invoices:
            try:
                # Confirm invoice if it's in draft
                if invoice.state == 'draft':
                    invoice.action_post()
                
                # Create payment if invoice is posted and not paid
                if invoice.state == 'posted' and invoice.payment_state != 'paid':
                    # Create payment using the payment register wizard
                    payment_wizard = self.env['account.payment.register'].with_context(
                        active_model='account.move',
                        active_ids=invoice.ids,
                    ).create({})
                    payment_wizard.action_create_payments()
                    paid_count += 1
                    
            except Exception as e:
                errors.append(_("Erreur pour %s: %s") % (invoice.name, str(e)))
        
        # Log results
        if paid_count > 0:
            self.message_post(
                body=_(
                    "<b>Paiements créés en masse :</b> %d paiement(s) créé(s)<br/>"
                    "<small>Par %s</small>"
                ) % (paid_count, self.env.user.name),
                author_id=self.env.user.partner_id.id,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )
        
        if errors:
            error_msg = _("Erreurs rencontrées :\n%s") % "\n".join(errors)
            self.message_post(
                body=_("<b>Erreurs lors de la création des paiements :</b><br/>%s") % error_msg,
                author_id=self.env.user.partner_id.id,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )
        
        # Reload the page to show updated state (payment creation is logged in chatter)
        return {
            "type": "ir.actions.client",
            "tag": "reload",
        }

