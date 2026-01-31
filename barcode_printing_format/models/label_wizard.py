import base64
import json

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ProductLabelLayout(models.TransientModel):
    _inherit = "product.label.layout"

    print_format = fields.Selection(
        selection_add=[("zpl_50x25_custom", "5x2.5cm Personnalisé (ZPL)")],
        ondelete={"zpl_50x25_custom": "set default"},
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

    def action_print(self):
        self.ensure_one()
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
        if self.print_format == "zpl_50x25_custom":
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

