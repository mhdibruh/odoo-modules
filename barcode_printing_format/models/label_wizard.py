import base64
import io
import json
import urllib.error
import urllib.request

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ProductLabelLayout(models.TransientModel):
    _inherit = "product.label.layout"

    print_format = fields.Selection(
        selection_add=[
            ("zpl_50x25_custom", "5x2.5cm Personnalisé (ZPL)"),
            ("pdf_50x25_custom", "5x2.5cm Personnalisé (PDF)"),
        ],
        ondelete={
            "zpl_50x25_custom": "set default",
            "pdf_50x25_custom": "set default",
        },
    )

    zpl_config_id = fields.Many2one(
        "barcode.label.config",
        string="Label configuration",
        compute="_compute_zpl_config_id",
        readonly=True,
    )

    is_massive = fields.Boolean(compute="_compute_is_massive", readonly=True)

    @api.depends_context("company")
    def _compute_zpl_config_id(self):
        Config = self.env["barcode.label.config"]
        for wiz in self:
            wiz.zpl_config_id = Config.get_company_config(wiz.env.company)

    @api.depends("product_ids", "product_tmpl_ids")
    def _compute_is_massive(self):
        MoveLine = self.env["stock.move.line"].sudo()
        for wiz in self:
            # Prefer context for large selections to avoid loading recordsets.
            active_ids = wiz.env.context.get("active_ids") or []
            if wiz.env.context.get("active_model") == "stock.picking" and active_ids:
                qty = MoveLine.search_count([("picking_id", "in", active_ids), ("qty_done", ">", 0), ("product_id", "!=", False)])
            else:
                qty = len(active_ids) or len(wiz.product_ids) or len(wiz.product_tmpl_ids) or 0
            wiz.is_massive = qty > 1000

    def _get_active_domain_or_ids_domain(self, model_name):
        ctx = dict(self.env.context)
        if ctx.get("active_domain"):
            return ctx["active_domain"]
        active_ids = ctx.get("active_ids") or []
        if not active_ids:
            return []
        return [("id", "in", active_ids)]

    def _get_print_domain_and_model(self):
        """Return (model_name, domain) based on the action context.
        If printing from pickings, labels must be generated from stock.move.line to access lot/serial.
        """
        active_model = self.env.context.get("active_model")
        active_ids = self.env.context.get("active_ids") or []

        # 0) If the wizard already has explicit move lines (standard stock behavior),
        #    always use them as source, this is the most reliable for pickings.
        if self.move_line_ids:
            return "stock.move.line", [("id", "in", self.move_line_ids.ids), ("qty_done", ">", 0), ("product_id", "!=", False)]

        # 1) If coming from a picking, always use stock.move.line so we can access lots/serials
        if active_model == "stock.picking" and active_ids:
            # Only get move lines that have been done (qty_done > 0) and have a product
            return "stock.move.line", [
                ("picking_id", "in", active_ids),
                ("qty_done", ">", 0),
                ("product_id", "!=", False),
            ]

        # 2) If coming from products, rely on the wizard's fields so multiple products are included.
        if active_model in ("product.product", "product.template"):
            # Prefer explicit wizard product_ids if present
            if self.product_ids:
                return "product.product", [("id", "in", self.product_ids.ids)]
            if self.product_tmpl_ids:
                # Expand templates to their main variants
                products = self.product_tmpl_ids.mapped("product_variant_id")
                return "product.product", [("id", "in", products.ids)]
            # Fallback: use active_ids on the corresponding model
            if active_ids:
                model_name = "product.product" if active_model == "product.product" else "product.template"
                return model_name, [("id", "in", active_ids)]
        return "product.product", self._get_active_domain_or_ids_domain("product.product")

    def _action_print_pdf_50x25(self):
        """Generate PDF by converting ZPL to PDF using Labelary API.
        This preserves the exact ZPL layout in PDF format.
        Handles Labelary API limits: max 50 labels per request, max 1 MB payload.
        """
        self.ensure_one()
        
        cfg = self.zpl_config_id.with_company(self.env.company)
        
        # Generate ZPL using the same logic as ZPL path
        max_sync = 1000
        model_name, domain = self._get_print_domain_and_model()
        Model = self.env[model_name].with_company(self.env.company).sudo()
        recs = Model.search(domain, order="id", limit=max_sync)
        if not recs:
            raise UserError(_("No records found to print."))
        
        # Build ZPL using existing job logic
        job = self.env["barcode.label.print.job"].new(
            {
                "company_id": self.env.company.id,
                "user_id": self.env.user.id,
                "model_name": model_name,
                "batch_size": max_sync,
                "copies_per_label": cfg.copies_per_label,
                "config_id": cfg.id,
            }
        )
        
        # Prepare API parameters
        dpi = int(cfg.zebra_dpi or 203)
        dpmm_value = int(round(dpi / 25.4))
        dpmm_str = f"{dpmm_value}dpmm"
        width_inches = round(cfg.width_mm / 25.4, 2)
        height_inches = round(cfg.height_mm / 25.4, 2)
        url = f"http://api.labelary.com/v1/printers/{dpmm_str}/labels/{width_inches}x{height_inches}/"
        
        # Labelary API limits: max 50 labels per request, max 1 MB payload
        MAX_LABELS_PER_REQUEST = 50
        MAX_PAYLOAD_SIZE = 1024 * 1024  # 1 MB
        
        # Count total labels and split into batches if needed
        if model_name == "stock.move.line":
            # For move lines, count actual labels (qty_done * copies)
            total_labels = sum(
                max(1, int(ml.get("qty_done", 1))) * max(1, cfg.copies_per_label)
                for ml in recs.read(["qty_done"])
            )
        else:
            # For products, count products * copies
            total_labels = len(recs) * max(1, cfg.copies_per_label)
        
        # If within limits, process all at once
        if total_labels <= MAX_LABELS_PER_REQUEST:
            if model_name == "stock.move.line":
                result = job._process_move_line_batch(cfg, recs)
                zpl_payload = result[0]
            else:
                fields_to_read = ["barcode", "default_code", "display_name"]
                vals_list = recs.read(fields_to_read)
                zpl = [job._build_zpl_for_product(cfg, vals) for vals in vals_list]
                zpl_payload = "".join(zpl) * max(1, cfg.copies_per_label)
            
            # Check payload size
            payload_bytes = zpl_payload.encode('utf-8')
            if len(payload_bytes) > MAX_PAYLOAD_SIZE:
                # Too large, need to split
                pdf_result = self._generate_pdf_in_batches(
                    job, cfg, recs, model_name, url, MAX_LABELS_PER_REQUEST, MAX_PAYLOAD_SIZE
                )
            else:
                # Single request
                pdf_result = self._call_labelary_api(url, payload_bytes)
        else:
            # Too many labels, split into batches
            pdf_result = self._generate_pdf_in_batches(
                job, cfg, recs, model_name, url, MAX_LABELS_PER_REQUEST, MAX_PAYLOAD_SIZE
            )
        
        # Handle single PDF or multiple PDFs
        base_filename = self._get_report_base_filename()
        
        # Check if result is a list (multiple PDFs) or single PDF
        if isinstance(pdf_result, list):
            # Multiple PDFs - try to create ZIP file, otherwise create individual attachments
            try:
                import zipfile
                # Create ZIP file with all PDFs
                zip_buffer = io.BytesIO()
                with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                    for idx, pdf_bytes in enumerate(pdf_result):
                        filename = f"{base_filename}_part{idx + 1:03d}.pdf"
                        zip_file.writestr(filename, pdf_bytes)
                
                zip_filename = f"{base_filename}_all_parts.zip"
                zip_data = zip_buffer.getvalue()
                
                attachment = self.env["ir.attachment"].sudo().create(
                    {
                        "name": zip_filename,
                        "type": "binary",
                        "datas": base64.b64encode(zip_data),
                        "mimetype": "application/zip",
                    }
                )
                return {
                    "type": "ir.actions.act_url",
                    "url": f"/web/content/{attachment.id}?download=true",
                    "target": "self",
                }
            except ImportError:
                # zipfile not available, create individual attachments
                attachments = []
                for idx, pdf_bytes in enumerate(pdf_result):
                    filename = f"{base_filename}_part{idx + 1:03d}.pdf"
                    attachment = self.env["ir.attachment"].sudo().create(
                        {
                            "name": filename,
                            "type": "binary",
                            "datas": base64.b64encode(pdf_bytes),
                            "mimetype": "application/pdf",
                        }
                    )
                    attachments.append(attachment.id)
                
                # Download first file immediately, user can access others from attachments
                return {
                    "type": "ir.actions.act_url",
                    "url": f"/web/content/{attachments[0]}?download=true",
                    "target": "self",
                }
        else:
            # Single PDF
            filename = f"{base_filename}.pdf"
            attachment = self.env["ir.attachment"].sudo().create(
                {
                    "name": filename,
                    "type": "binary",
                    "datas": base64.b64encode(pdf_result),
                    "mimetype": "application/pdf",
                }
            )
            return {
                "type": "ir.actions.act_url",
                "url": f"/web/content/{attachment.id}?download=true",
                "target": "self",
            }
    
    def _call_labelary_api(self, url, zpl_bytes):
        """Call Labelary API to convert ZPL to PDF."""
        try:
            req = urllib.request.Request(url, data=zpl_bytes, method='POST')
            req.add_header('Accept', 'application/pdf')
            req.add_header('Content-Type', 'application/x-www-form-urlencoded')
            
            with urllib.request.urlopen(req, timeout=30) as response:
                pdf_bytes = response.read()
                
            if not pdf_bytes or len(pdf_bytes) < 100:
                raise ValueError("Labelary API returned empty or invalid PDF")
            return pdf_bytes
            
        except urllib.error.HTTPError as e:
            if e.code == 413:
                raise UserError(
                    _("Labelary API request too large (413).\n\n")
                    + _("The ZPL payload exceeds 1 MB or contains more than 50 labels.\n")
                    + _("Please use the ZPL (.zpl.txt) option instead for large batches.")
                )
            elif e.code == 404:
                raise UserError(
                    _("Labelary API endpoint not found (404).\n\n")
                    + _("URL: %s\n\n") % url
                    + _("Please check https://labelary.com/service.html or use the ZPL (.zpl.txt) option instead.")
                )
            raise UserError(
                _("Labelary API error (%(code)s): %(error)s\n\n")
                % {"code": e.code, "error": str(e)}
                + _("Please use the ZPL (.zpl.txt) option instead.")
            )
        except urllib.error.URLError as e:
            raise UserError(
                _("Failed to connect to Labelary API: %(error)s\n\n")
                % {"error": str(e)}
                + _("Please check your internet connection or use the ZPL (.zpl.txt) option instead.")
            )
        except Exception as e:
            raise UserError(
                _("Failed to convert ZPL to PDF: %(error)s\n\n")
                % {"error": str(e)}
                + _("Please use the ZPL (.zpl.txt) option instead.")
            )
    
    def _generate_pdf_in_batches(self, job, cfg, recs, model_name, url, max_labels, max_size):
        """Generate PDF by splitting into batches and merging results.
        Handles Labelary API limits: max 50 labels per request, max 1 MB payload.
        """
        # Try to merge PDFs using PyPDF2 if available
        try:
            from PyPDF2 import PdfMerger
            can_merge = True
        except ImportError:
            can_merge = False
        
        pdf_parts = []
        copies = max(1, cfg.copies_per_label)
        
        if model_name == "stock.move.line":
            # For move lines, accumulate records until we approach the label limit
            # Each move line can have different qty_done, so we need to track label count
            batch_recs = []
            batch_label_count = 0
            
            for rec in recs:
                qty = max(1, int(rec.qty_done or 1))
                labels_for_this_rec = qty * copies
                
                # Check if adding this record would exceed the limit
                if batch_label_count + labels_for_this_rec > max_labels and batch_recs:
                    # Process current batch
                    batch_recordset = self.env[model_name].browse([r.id for r in batch_recs])
                    result = job._process_move_line_batch(cfg, batch_recordset)
                    zpl_payload = result[0]
                    payload_bytes = zpl_payload.encode('utf-8')
                    
                    if len(payload_bytes) > max_size:
                        raise UserError(
                            _("Labelary API request too large (exceeds 1 MB).\n\n")
                            + _("Please use the ZPL (.zpl.txt) option instead for very large labels.")
                        )
                    
                    pdf_bytes = self._call_labelary_api(url, payload_bytes)
                    pdf_parts.append(pdf_bytes)
                    
                    # Start new batch
                    batch_recs = [rec]
                    batch_label_count = labels_for_this_rec
                else:
                    batch_recs.append(rec)
                    batch_label_count += labels_for_this_rec
            
            # Process remaining batch
            if batch_recs:
                batch_recordset = self.env[model_name].browse([r.id for r in batch_recs])
                result = job._process_move_line_batch(cfg, batch_recordset)
                zpl_payload = result[0]
                payload_bytes = zpl_payload.encode('utf-8')
                
                if len(payload_bytes) > max_size:
                    raise UserError(
                        _("Labelary API request too large (exceeds 1 MB).\n\n")
                        + _("Please use the ZPL (.zpl.txt) option instead for very large labels.")
                    )
                
                pdf_bytes = self._call_labelary_api(url, payload_bytes)
                pdf_parts.append(pdf_bytes)
        else:
            # For products, simple batching by record count
            batch_size = max_labels // copies
            for i in range(0, len(recs), batch_size):
                batch_recs = recs[i:i + batch_size]
                
                fields_to_read = ["barcode", "default_code", "display_name"]
                vals_list = batch_recs.read(fields_to_read)
                zpl = [job._build_zpl_for_product(cfg, vals) for vals in vals_list]
                zpl_payload = "".join(zpl) * copies
                
                payload_bytes = zpl_payload.encode('utf-8')
                
                if len(payload_bytes) > max_size:
                    raise UserError(
                        _("Labelary API request too large (exceeds 1 MB).\n\n")
                        + _("Please use the ZPL (.zpl.txt) option instead for very large labels.")
                    )
                
                pdf_bytes = self._call_labelary_api(url, payload_bytes)
                pdf_parts.append(pdf_bytes)
        
        # Return list of PDFs instead of merging
        # This allows downloading multiple files without requiring PyPDF2
        if len(pdf_parts) == 1:
            return pdf_parts[0]
        else:
            # Return list of PDFs - caller will handle multiple files
            return pdf_parts

    def _get_report_base_filename(self):
        """Base filename for the 5x2.5cm PDF report.

        - If printing from a single picking: use the picking name (e.g., WH/IN/00009)
        - Otherwise: fallback to 'labels_50x25'
        """
        self.ensure_one()
        ctx = self.env.context or {}
        name = "labels_50x25"

        if ctx.get("active_model") == "stock.picking":
            active_ids = ctx.get("active_ids") or []
            if active_ids:
                picking = self.env["stock.picking"].browse(active_ids[0])
                if picking and picking.name:
                    name = picking.name
        return name

    def action_print(self):
        self.ensure_one()
        if self.print_format == "pdf_50x25_custom":
            # PDF path: small/medium jobs only, no mass-print to avoid huge PDFs.
            return self._action_print_pdf_50x25()
        if self.print_format != "zpl_50x25_custom":
            return super().action_print()

        # For massive jobs, always delegate to the background job engine.
        if self.is_massive:
            return self.action_mass_print()

        cfg = self.zpl_config_id.with_company(self.env.company)

        # Build ZPL payload synchronously for a limited number of records
        max_sync = 1000
        model_name, domain = self._get_print_domain_and_model()
        Model = self.env[model_name].with_company(self.env.company).sudo()
        recs = Model.search(domain, order="id", limit=max_sync)
        if not recs:
            raise UserError(_("No records found to print."))

        # Build ZPL using existing job logic but DO NOT send to printer
        job = self.env["barcode.label.print.job"].new(
            {
                "company_id": self.env.company.id,
                "user_id": self.env.user.id,
                "model_name": model_name,
                "batch_size": max_sync,
                "copies_per_label": cfg.copies_per_label,
                "config_id": cfg.id,
            }
        )

        # Build the ZPL payload using the same optimized logic as background jobs
        if model_name == "stock.move.line":
            payload, _, _ = job._process_move_line_batch(cfg, recs)
        else:
            fields_to_read = ["barcode", "default_code", "display_name"]
            vals_list = recs.read(fields_to_read)
            zpl = [job._build_zpl_for_product(cfg, vals) for vals in vals_list]
            payload = "".join(zpl) * max(1, cfg.copies_per_label)

        # If a Zebra host is configured, send directly to the printer (no download).
        if cfg.zebra_host and cfg.zebra_host.strip():
            payload_bytes = payload.encode("utf-8", errors="ignore")
            try:
                self.env["barcode.label.print.job"]._tcp_send(
                    payload_bytes,
                    cfg.zebra_host.strip(),
                    cfg.zebra_port,
                )
                # Success: close the wizard after sending to printer.
                return {"type": "ir.actions.act_window_close"}
            except Exception as e:
                # If printing fails, show error and offer download as fallback
                error_msg = str(e)
                raise UserError(
                    _("Failed to send labels to printer at %(host)s:%(port)s\n\nError: %(error)s\n\n")
                    % {"host": cfg.zebra_host, "port": cfg.zebra_port, "error": error_msg}
                    + _("Please check:\n")
                    + _("1. Printer is powered on and connected to the network\n")
                    + _("2. IP address is correct\n")
                    + _("3. Port %(port)s is open\n")
                    % {"port": cfg.zebra_port}
                    + _("4. Firewall allows connections from Odoo server\n\n")
                    + _("You can download the ZPL file instead by leaving the 'Zebra printer IP/Host' field empty in Settings.")
                )

        # Fallback: no printer configured → download ZPL .txt
        attachment = self.env["ir.attachment"].sudo().create(
            {
                "name": "labels_50x25.zpl.txt",
                "type": "binary",
                "datas": base64.b64encode(payload.encode("utf-8")),
                "mimetype": "text/plain",
            }
        )
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment.id}?download=true",
            "target": "self",
        }

    def process(self):
        """Odoo's label wizard commonly uses `process()` as the main button.
        We route to our ZPL workflow when our custom format is selected.
        """
        self.ensure_one()
        if self.print_format in ("zpl_50x25_custom", "pdf_50x25_custom"):
            return self.action_print()
        return super().process()

    def action_mass_print(self):
        self.ensure_one()
        if self.print_format != "zpl_50x25_custom":
            raise UserError(_("Mass printing is only available for the 5x2.5cm custom ZPL format."))

        cfg = self.zpl_config_id.with_company(self.env.company)
        if not cfg.zebra_host:
            raise UserError(
                _("Zebra printer IP/Host is not configured.\n\n")
                + _("Please go to: Settings → Administration → Printing → Labels 5x2.5 (ZPL)\n")
                + _("and fill in the 'Zebra printer IP/Host' field (e.g., 192.168.1.100).")
            )

        model_name, domain = self._get_print_domain_and_model()
        if not domain:
            raise UserError(_("No products found to print."))

        job = self.env["barcode.label.print.job"].create(
            {
                "company_id": self.env.company.id,
                "user_id": self.env.user.id,
                "model_name": model_name,
                "domain_json": json.dumps(domain),
                "batch_size": 500,
                "copies_per_label": cfg.copies_per_label,
                "config_id": cfg.id,
            }
        )
        job._compute_total()
        return {
            "type": "ir.actions.act_window",
            "name": _("Mass label printing"),
            "res_model": "barcode.label.print.job",
            "res_id": job.id,
            "view_mode": "form",
            "target": "current",
        }

