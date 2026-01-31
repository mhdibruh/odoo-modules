import json
import socket
import time

from odoo import _, fields, models
from odoo.exceptions import UserError


class LabelPrintJob(models.Model):
    _name = "barcode.label.print.job"
    _description = "ZPL Label Print Job"
    _order = "id desc"

    state = fields.Selection(
        [
            ("queued", "Queued"),
            ("running", "Running"),
            ("paused", "Paused"),
            ("done", "Done"),
            ("failed", "Failed"),
            ("cancelled", "Cancelled"),
        ],
        default="queued",
        required=True,
        index=True,
    )

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, index=True)
    user_id = fields.Many2one("res.users", required=True, default=lambda self: self.env.user, index=True)

    model_name = fields.Selection(
        [("product.product", "Product Variant"), ("product.template", "Product"), ("stock.move.line", "Stock Move Line")],
        default="product.product",
    )
    domain_json = fields.Text(string="Domain (JSON)", default="[]")
    last_id = fields.Integer(string="Last processed ID", default=0)

    total_qty = fields.Integer(string="Total labels", default=0)
    done_qty = fields.Integer(string="Printed labels", default=0)

    batch_size = fields.Integer(default=500, required=True)
    copies_per_label = fields.Integer(default=1, required=True)

    config_id = fields.Many2one("barcode.label.config", required=True, ondelete="restrict")


    error_message = fields.Text()
    started_at = fields.Datetime()
    finished_at = fields.Datetime()
    last_batch_seconds = fields.Float()
    last_batch_count = fields.Integer()

    def action_pause(self):
        self.filtered(lambda j: j.state in ("queued", "running")).write({"state": "paused"})

    def action_resume(self):
        self.filtered(lambda j: j.state in ("paused",)).write({"state": "queued"})

    def action_cancel(self):
        self.filtered(lambda j: j.state in ("queued", "running", "paused")).write({"state": "cancelled"})

    def _tcp_send(self, payload: bytes, host: str, port: int, timeout=10):
        if not host or not host.strip():
            raise UserError(_("Zebra printer host/IP is not configured."))
        host = host.strip()
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.settimeout(timeout)
            s.connect((host, int(port)))
            s.sendall(payload)
        except socket.timeout:
            raise UserError(
                _("Connection timeout: Could not reach printer at %(host)s:%(port)s within %(timeout)s seconds.")
                % {"host": host, "port": port, "timeout": timeout}
            )
        except socket.gaierror as e:
            raise UserError(
                _("DNS/Network error: Could not resolve hostname '%(host)s'. Error: %(error)s")
                % {"host": host, "error": str(e)}
            )
        except ConnectionRefusedError:
            raise UserError(
                _("Connection refused: Printer at %(host)s:%(port)s is not accepting connections.\n\n")
                % {"host": host, "port": port}
                + _("Make sure:\n")
                + _("- Printer is powered on\n")
                + _("- Port %(port)s is open on the printer\n")
                % {"port": port}
                + _("- Printer is on the same network or reachable from Odoo server")
            )
        except OSError as e:
            raise UserError(
                _("Network error connecting to printer at %(host)s:%(port)s\n\nError: %(error)s")
                % {"host": host, "port": port, "error": str(e)}
            )
        finally:
            try:
                s.close()
            except Exception:
                pass

    def _mm_to_dots(self, mm, dpi):
        # 1 inch = 25.4mm
        return int(round(float(mm) * float(dpi) / 25.4))

    def _zpl_escape(self, s):
        # Prevent breaking ZPL with control characters.
        # Minimal safe escaping: remove CR/LF and carets.
        if not s:
            return ""
        return str(s).replace("\r", " ").replace("\n", " ").replace("^", " ").strip()

    def _is_ean13(self, s):
        if not s:
            return False
        s = str(s).strip()
        return len(s) == 13 and s.isdigit()

    def _build_zpl_for_product(self, cfg, product_vals):
        dpi = int(cfg.zebra_dpi)
        width = self._mm_to_dots(cfg.width_mm, dpi)
        height = self._mm_to_dots(cfg.height_mm, dpi)

        # Fixed layout to mimic the stock 50x25mm ZPL style you showed.
        margin_x = int(round(width * 0.05))  # ~20 when width ~= 400
        usable_w = max(50, width - 2 * margin_x)

        name = self._zpl_escape((product_vals.get("display_name") or "")[:50])
        raw_barcode = (product_vals.get("barcode") or "").strip()
        default_code = (product_vals.get("default_code") or "").strip()

        has_ean = self._is_ean13(raw_barcode)
        # EAN: ONLY use product barcode (never fallback to default_code)
        ean_value = raw_barcode if raw_barcode else ""
        # SN: use default_code (which will be lot_name when called from move lines, empty if no lot)
        sn_value = default_code if default_code else ""

        # Positions approximated from your example (for 400x200 dots)
        y_name = int(round(height * 0.08))        # ~16
        y_ean_label = int(round(height * 0.19))   # ~38
        y_ean = int(round(height * 0.27))         # ~54
        # Move SN higher up on the label
        y_sn_label = int(round(height * 0.50))     # ~100 (moved up)
        y_sn_barcode = int(round(height * 0.58))  # ~116 (moved up, below SN label)

        # Base sizes
        ean_h = int(round(height * 0.14))  # ~28 (smaller EAN)
        sn_h = int(round(height * 0.22))   # ~44

        # Estimate barcode width (in dots) to center it and only shrink when it would overflow.
        # IMPORTANT: these helpers are static to avoid per-label function re-definition overhead
        # when printing tens of thousands of labels.

        # EAN barcode sizing/centering: keep ^BY2 unless it would overflow, then use ^BY1.
        # Use EAN-13 width estimation if valid EAN-13, else Code128 width estimation
        ean_by_w = 2
        if ean_value:
            if has_ean:
                ean_est_w = self._estimate_ean13_width_dots(ean_by_w)
            else:
                ean_est_w = self._estimate_code128_width_dots(len(ean_value), ean_by_w)
            if ean_est_w > usable_w:
                ean_by_w = 1
                ean_est_w = (
                    self._estimate_ean13_width_dots(ean_by_w)
                    if has_ean
                    else self._estimate_code128_width_dots(len(ean_value), ean_by_w)
                )
            ean_x = self._pick_centered_x(width, margin_x, ean_est_w)
        else:
            ean_x = margin_x + 20

        # SN barcode sizing/centering: keep ^BY2 unless it would overflow, then use ^BY1.
        sn_by_w = 2
        if sn_value:
            sn_est_w = self._estimate_code128_width_dots(len(sn_value), sn_by_w)
            if sn_est_w > usable_w:
                sn_by_w = 1
                sn_est_w = self._estimate_code128_width_dots(len(sn_value), sn_by_w)
            sn_x = self._pick_centered_x(width, margin_x, sn_est_w)
        else:
            sn_x = margin_x + 20

        # If SN is long (>=10), ensure it NEVER overflows:
        # - force a narrower barcode (module width ^BY1) and slightly narrower ratio
        # - keep it centered based on the adjusted width
        # - apply a small left bias (visual + safety)
        sn_by_ratio = 2
        if sn_value and len(sn_value) >= 10:
            sn_by_ratio = 1
            sn_by_w = 1
            sn_est_w = self._estimate_code128_width_dots(len(sn_value), sn_by_w)
            sn_x = self._pick_centered_x(width, margin_x, sn_est_w)
            sn_x = max(margin_x, sn_x - 10)

        lines = [
            "^XA",
            "^CI28",
            f"^PW{width}",
            f"^LL{height}",
            "^LH0,0",
        ]

        # Product name, single line, left aligned, with FB.
        if name:
            lines.append(f"^FO{margin_x},{y_name}^A0N,18,18^FB{usable_w},1,0,L^FD{name}^FS")

        # EAN label
        lines.append(f"^FO{margin_x},{y_ean_label}^A0N,14,14^FDEAN:^FS")

        # EAN barcode: use EAN-13 (^BEN) if valid 13-digit, otherwise Code128 (^BCN)
        if ean_value:
            safe_ean = self._zpl_escape(ean_value)
            if has_ean:
                # Valid EAN-13: use ^BEN
                lines.append(f"^FO{ean_x},{y_ean}^BY{ean_by_w},2,{ean_h}^BEN,{ean_h},Y,N")
                lines.append(f"^FD{safe_ean}^FS")
            else:
                # Not valid EAN-13: use Code128 as fallback
                lines.append(f"^FO{ean_x},{y_ean}^BY{ean_by_w},2,{ean_h}^BCN,{ean_h},Y,N,N^FD{safe_ean}^FS")

        # SN label + SN barcode (lot/serial)
        if sn_value:
            safe_sn = self._zpl_escape(sn_value)
            # Text label only (no value printed after SN:)
            lines.append(f"^FO{margin_x},{y_sn_label}^A0N,14,14^FDSN:^FS")
            # Barcode for SN/lot (Code128), big and left-aligned
            lines.append(f"^FO{sn_x},{y_sn_barcode}^BY{sn_by_w},{sn_by_ratio},{sn_h}^BCN,{sn_h},Y,N,N^FD{safe_sn}^FS")
        else:
            lines.append(f"^FO{margin_x},{y_sn_label}^A0N,14,14^FDSN:^FS")

        lines.append("^XZ")
        return "\n".join(lines) + "\n"

    def _iter_products(self, job, limit):
        Model = self.env[job.model_name].with_company(job.company_id).sudo()
        domain = json.loads(job.domain_json or "[]")
        domain = domain + [("id", ">", job.last_id)]
        return Model.search(domain, order="id", limit=limit)

    @staticmethod
    def _estimate_code128_width_dots(char_len, module_w):
        """Rough (but stable) Code128 width estimate in dots to keep centering/fit predictable."""
        return max(0, (11 * int(char_len) + 35) * int(module_w))

    @staticmethod
    def _estimate_ean13_width_dots(module_w):
        """EAN-13 is 95 modules; add quiet zones (~10 modules each side) => ~115 modules total."""
        return 115 * int(module_w)

    @staticmethod
    def _pick_centered_x(label_width_dots, margin_x, estimated_width_dots):
        """Center within full width while respecting margins."""
        x = int(round((label_width_dots - estimated_width_dots) / 2.0))
        x = max(margin_x, x)
        x = min(x, max(margin_x, label_width_dots - margin_x - estimated_width_dots))
        return x

    def _compute_total(self):
        for job in self:
            Model = self.env[job.model_name].with_company(job.company_id).sudo()
            domain = json.loads(job.domain_json or "[]")
            if job.model_name == "stock.move.line":
                # For move lines, sum qty_done efficiently with read_group (single SQL).
                # Domain is expected to exclude qty_done <= 0 (wizard enforces it), but we still guard.
                res = Model.read_group(domain, ["qty_done:sum"], [])
                total_units = int(res[0].get("qty_done_sum") or 0) if res else 0
                copies = max(1, int(job.copies_per_label or 1))
                job.total_qty = max(0, total_units) * copies
            else:
                # For products, multiply by copies_per_label
                job.total_qty = Model.search_count(domain) * max(1, job.copies_per_label)

    def _cron_process_jobs(self):
        jobs = self.search([("state", "in", ("queued",))], order="id", limit=5)
        for job in jobs:
            job.with_context(barcode_print_job_cron=True)._process_one_batch()

    def _process_one_batch(self):
        self.ensure_one()
        if self.state in ("paused", "cancelled", "done", "failed"):
            return

        if not self.started_at:
            self.started_at = fields.Datetime.now()

        self.state = "running"
        cfg = self.config_id.with_company(self.company_id)

        t0 = time.time()
        recs = self._iter_products(self, limit=self.batch_size)
        if not recs:
            self.write({"state": "done", "finished_at": fields.Datetime.now()})
            return

        if self.model_name == "stock.move.line":
            payload, local_done, last_id = self._process_move_line_batch(cfg, recs)
        else:
            payload, local_done, last_id = self._process_product_batch(cfg, recs)

        payload = payload.encode("utf-8", errors="ignore")
        try:
            self._tcp_send(payload, cfg.zebra_host, cfg.zebra_port)
        except Exception as e:
            self.write({"state": "failed", "error_message": str(e), "finished_at": fields.Datetime.now()})
            return

        dt = time.time() - t0
        self.write(
            {
                "last_id": last_id,
                "done_qty": self.done_qty + local_done,
                "last_batch_seconds": dt,
                "last_batch_count": local_done,
            }
        )
        # Release locks and keep memory stable for very large jobs (cron/background only)
        if self.env.context.get("barcode_print_job_cron"):
            self.env.cr.commit()

    def _process_product_batch(self, cfg, products):
        fields_to_read = ["barcode", "default_code", "display_name"]
        vals_list = products.read(fields_to_read)

        zpl_chunks = []
        local_done = 0
        for vals in vals_list:
            zpl_one = self._build_zpl_for_product(cfg, vals)
            copies = max(1, int(self.copies_per_label))
            zpl_chunks.append(zpl_one * copies)
            local_done += copies
        payload = "".join(zpl_chunks)
        return payload, local_done, products[-1].id

    def _process_move_line_batch(self, cfg, move_lines):
        # Build ZPL per move line using product barcode and lot as serial.
        # Read all needed fields including qty_done to handle multiple labels per line
        lines_vals = move_lines.read(["product_id", "lot_id", "lot_name", "qty_done"])
        product_ids = {v["product_id"][0] for v in lines_vals if v.get("product_id")}
        products = self.env["product.product"].sudo().browse(product_ids)
        prod_map = {p["id"]: p for p in products.read(["barcode", "default_code", "display_name"])}

        zpl_chunks = []
        local_done = 0
        copies = max(1, int(self.copies_per_label or 1))
        for v in lines_vals:
            if not v.get("product_id"):
                continue
            prod_id = v["product_id"][0]
            prod = prod_map.get(prod_id, {})
            
            # Get lot name: prefer lot_id[1] (name from relation), else lot_name field, else empty
            lot_name = ""
            if v.get("lot_id"):
                if isinstance(v["lot_id"], (list, tuple)) and len(v["lot_id"]) > 1:
                    lot_name = str(v["lot_id"][1]).strip()
            if not lot_name and v.get("lot_name"):
                lot_name = str(v["lot_name"]).strip()
            
            # Get product barcode (required for EAN)
            product_barcode = prod.get("barcode") or ""
            
            # Build one label per qty_done (if qty_done = 10, print 10 labels)
            qty = max(1, int(v.get("qty_done", 1)))
            
            product_vals = {
                "display_name": prod.get("display_name") or v["product_id"][1],
                # EAN: ONLY product barcode (never fallback to default_code)
                "barcode": product_barcode,
                # SN: strictly lot/serial number (empty if no lot)
                "default_code": lot_name,
            }
            zpl_one = self._build_zpl_for_product(cfg, product_vals)
            # Print one label per unit (qty_done)
            zpl_chunks.append(zpl_one * (qty * copies))
            local_done += qty * copies
        payload = "".join(zpl_chunks)
        return payload, local_done, move_lines[-1].id if move_lines else 0

