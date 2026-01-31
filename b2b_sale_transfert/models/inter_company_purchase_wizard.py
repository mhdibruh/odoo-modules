# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class InterCompanyPurchaseWizard(models.TransientModel):
    _name = "inter.company.purchase.wizard"
    _description = "Inter-Company Purchase Distribution Wizard"

    source_po_id = fields.Many2one(
        "purchase.order",
        string="Source Purchase Order",
        required=False,
        readonly=True,
    )
    source_so_id = fields.Many2one(
        "sale.order",
        string="Source Sale Order",
        required=False,
        readonly=True,
    )
    source_company_id = fields.Many2one(
        "res.company",
        string="Source Company",
        required=True,
        readonly=True,
    )
    target_company_ids = fields.Many2many(
        "res.company",
        "inter_company_wizard_company_rel",
        "wizard_id",
        "company_id",
        string="Target Companies",
        required=True,
        domain="[('id', '!=', source_company_id)]",
        help="Select one or more companies to receive this purchase order",
    )
    margin_percentage = fields.Float(
        string="Additional Margin %",
        required=True,
        default=0.0,
        help="Enter margin percentage (e.g., 50 for 50% margin = 0.50 multiplier)",
    )
    po_state = fields.Selection(
        [
            ("draft", "Draft"),
            ("sent", "RFQ Sent"),
            ("to approve", "To Approve"),
            ("purchase", "Purchase Order"),
            ("done", "Locked"),
            ("cancel", "Cancelled"),
        ],
        string="Purchase Order Status",
        required=True,
        default="draft",
        help="Initial status for the created purchase orders",
    )
    create_sale_order = fields.Boolean(
        string="Create Sale Order",
        default=True,
        help="Automatically create sale order in source company (as supplier)",
    )
    keep_partner_ref_empty = fields.Boolean(
        string="Laisser la référence fournisseur vide",
        default=False,
        help="Si coché, le champ Référence fournisseur restera vide jusqu'à modification manuelle",
    )

    @api.constrains("target_company_ids")
    def _check_target_companies(self):
        """Ensure at least one target company is selected."""
        if not self.target_company_ids:
            raise ValidationError(_("At least one target company must be selected."))

    @api.constrains("margin_percentage")
    def _check_margin(self):
        """Validate margin percentage."""
        if self.margin_percentage < 0:
            raise ValidationError(_("Margin percentage cannot be negative."))

    def _ensure_partner_rank(self, partner, company, rank_type="supplier", cache=None):
        """
        Ensure partner has the required rank (supplier/customer) in the company.
        Optimized: uses cache and only writes when necessary.
        """
        cache = cache or {}
        cache_key = (partner.id, company.id, rank_type)
        
        if cache_key in cache:
            return
        
        rank_field = f"{rank_type}_rank"
        partner_env = self.env["res.partner"].with_company(company)
        partner_data_list = partner_env.browse(partner.id).read([rank_field], load=False)
        
        # read() returns a list, get first element
        partner_data = partner_data_list[0] if partner_data_list else {}
        
        if not partner_data.get(rank_field, 0):
            partner_env.browse(partner.id).sudo().write({rank_field: 1})
        
        cache[cache_key] = True

    def _preload_products(self, source_order, target_company):
        """
        Preload all products from source order (PO or SO) in target company context.
        Returns dict: {identifier: target_product} for fast lookup.
        Optimized: single bulk query instead of N queries.
        """
        product_env = self.env["product.product"].with_company(target_company)
        
        # Collect unique product identifiers (use sets to avoid duplicates)
        default_codes = set()
        barcodes = set()
        product_names = set()
        
        for line in source_order.order_line:
            product = line.product_id
            if product.default_code:
                default_codes.add(product.default_code)
            if product.barcode:
                barcodes.add(product.barcode)
            product_names.add(product.name)
        
        found_products = {}
        
        # Single bulk search with OR conditions (most efficient)
        if default_codes or barcodes:
            domain = []
            if default_codes:
                domain.append(("default_code", "in", list(default_codes)))
            if barcodes:
                if domain:
                    domain = ["|"] + domain
                domain.append(("barcode", "in", list(barcodes)))
            
            products = product_env.search(domain)
            for product in products:
                if product.default_code:
                    found_products[product.default_code] = product
                if product.barcode:
                    found_products[product.barcode] = product
        
        # Also search by template name (fallback)
        if product_names:
            templates = self.env["product.template"].with_company(target_company).search(
                [("name", "in", list(product_names))]
            )
            for template in templates:
                variant = template.product_variant_ids[:1]
                if variant and template.name not in found_products:
                    found_products[template.name] = variant
        
        return found_products

    def _get_or_create_product(self, source_product, target_company, preloaded_products=None, product_cache=None, product_messages=None):
        """
        Get product in target company or create it if it doesn't exist.
        Optimized: uses preloaded products dict for instant lookup.
        """
        product_cache = product_cache or {}
        product_messages = product_messages or []
        
        cache_key = (source_product.id, target_company.id)
        if cache_key in product_cache:
            return product_cache[cache_key]

        target_product = None
        
        # Try preloaded products first (fastest - O(1) lookup)
        if preloaded_products:
            target_product = (
                preloaded_products.get(source_product.default_code) if source_product.default_code else None
            ) or (
                preloaded_products.get(source_product.barcode) if source_product.barcode else None
            ) or preloaded_products.get(source_product.name)

        # Fallback: search if not found in preloaded (rare case)
        if not target_product:
            product_env = self.env["product.product"].with_company(target_company)
            domain = []
            if source_product.default_code:
                domain.append(("default_code", "=", source_product.default_code))
            if source_product.barcode:
                if domain:
                    domain = ["|"] + domain
                domain.append(("barcode", "=", source_product.barcode))
            
            if domain:
                target_product = product_env.search(domain, limit=1)
            
            if not target_product:
                target_template = self.env["product.template"].with_company(target_company).search(
                    [("name", "=", source_product.name)], limit=1
                )
                if target_template:
                    target_product = target_template.product_variant_ids[:1]

        # Create product if not found
        if not target_product:
            target_product = source_product.with_company(target_company).copy({
                "company_id": target_company.id,
            })
            product_messages.append({
                "model": "product.product",
                "res_id": target_product.id,
                "message_type": "notification",
                "body": _(
                    "Product created automatically from inter-company transfer from company %s"
                    % self.source_company_id.name
                ),
            })

        product_cache[cache_key] = target_product
        return target_product

    def _calculate_adjusted_price(self, source_price, source_currency, target_currency, margin_multiplier, date, taxes=None):
        """
        Calculate adjusted price with currency conversion and margin.
        Margin is applied on TTC (price including tax) price.
        Returns HT (price excluding tax) for order line.
        Optimized: skips conversion if currencies are the same.
        """
        # Convert currency if needed
        if source_currency.id == target_currency.id:
            base_price_ht = source_price
        else:
            base_price_ht = source_currency._convert(
                source_price, target_currency, self.source_company_id, date
            )
        
        # Calculate TTC price (price including tax)
        # Example: HT = 50 DH, TVA 20% = 10 DH, TTC = 60 DH
        tax_result = None
        if taxes:
            tax_result = taxes.compute_all(
                base_price_ht,
                currency=target_currency,
                quantity=1.0,
                product=None,
                partner=None,
            )
            price_ttc = tax_result['total_included']
        else:
            price_ttc = base_price_ht
        
        # Apply margin on TTC price (add margin percentage to total)
        # Example: TTC = 60 DH, Margin 50% → 60 + (60 × 50%) = 60 × 1.50 = 90 DH
        # margin_multiplier = 1.0 + (margin_percentage / 100.0)
        # So: 60 × 1.50 = 90 DH (which is 60 + 30 = 90)
        adjusted_price_ttc = price_ttc * margin_multiplier
        
        # Convert back to HT (excluding tax) for the order line
        if tax_result and tax_result.get('total_excluded', 0) > 0:
            # Calculate tax ratio from original computation
            tax_ratio = (tax_result['total_included'] - tax_result['total_excluded']) / tax_result['total_excluded']
            # Reverse: if TTC = HT * (1 + ratio), then HT = TTC / (1 + ratio)
            adjusted_price_ht = adjusted_price_ttc / (1 + tax_ratio) if tax_ratio > 0 else adjusted_price_ttc
        else:
            # No taxes or invalid tax result, TTC = HT
            adjusted_price_ht = adjusted_price_ttc
        
        return adjusted_price_ht

    def _convert_uom(self, qty, source_uom, target_uom):
        """Convert quantity from source UOM to target UOM."""
        if source_uom.id == target_uom.id:
            return qty
        return source_uom._compute_quantity(qty, target_uom)

    def _prepare_order_line(self, source_line, target_product, target_company, source_currency, target_currency, margin_multiplier, tax_type="purchase", source_date=None):
        """
        Prepare order line values for PO or SO.
        Unified method to avoid code duplication.
        Margin is applied on TTC price.
        Uses taxes from source order (same taxes as original).
        """
        # Use taxes from source line (works for both PO and SO)
        # PO lines have taxes_id (Many2many), SO lines have tax_id (Many2many)
        if hasattr(source_line, 'taxes_id'):
            source_taxes = source_line.taxes_id
        elif hasattr(source_line, 'tax_id'):
            source_taxes = source_line.tax_id
        else:
            source_taxes = self.env['account.tax']
        
        # Get date from source order (PO or SO) - optimized: avoid redundant checks
        if not source_date:
            source_order = self.source_po_id or self.source_so_id
            if source_order:
                source_date = source_order.date_order.date()
            else:
                source_date = fields.Datetime.now().date()
        
        # Calculate adjusted price (margin applied on TTC, returns HT)
        adjusted_price = self._calculate_adjusted_price(
            source_line.price_unit,
            source_currency,
            target_currency,
            margin_multiplier,
            source_date,
            taxes=source_taxes,
        )
        
        target_uom = target_product.uom_po_id if tax_type == "purchase" else target_product.uom_id
        target_uom = target_uom or target_product.uom_id
        
        # Get quantity and UOM from source line (works for both PO and SO)
        source_qty = source_line.product_qty if hasattr(source_line, 'product_qty') else source_line.product_uom_qty
        source_uom = source_line.product_uom
        
        converted_qty = self._convert_uom(source_qty, source_uom, target_uom)
        tax_field = "taxes_id" if tax_type == "purchase" else "tax_id"
        qty_field = "product_qty" if tax_type == "purchase" else "product_uom_qty"
        
        line_vals = {
            "product_id": target_product.id,
            "name": source_line.name or target_product.display_name,
            qty_field: converted_qty,
            "product_uom": target_uom.id,
            "price_unit": adjusted_price,
            tax_field: [(6, 0, source_taxes.ids)],
        }
        
        # date_planned only exists on purchase.order.line, not sale.order.line
        if tax_type == "purchase" and hasattr(source_line, 'date_planned'):
            line_vals["date_planned"] = source_line.date_planned
        
        return line_vals

    def _create_purchase_order(self, target_company, sale_order=None, preloaded_products=None, product_cache=None, product_messages=None, partner_cache=None):
        """
        Create a purchase order in the target company.
        Optimized: uses preloaded products and unified methods.
        Links to sale order if provided.
        Can work with source_po_id or source_so_id.
        """
        # Determine source order (PO or SO)
        source_order = self.source_po_id or self.source_so_id
        if not source_order:
            raise UserError(_("No source order (PO or SO) specified."))
        
        source_company = self.source_company_id

        # Initialize caches with defaults
        product_cache = product_cache or {}
        product_messages = product_messages or []
        partner_cache = partner_cache or {}

        # Ensure vendor setup
        source_partner = source_company.partner_id
        if not source_partner:
            raise UserError(_("Source company '%s' does not have a partner configured.") % source_company.name)
        
        self._ensure_partner_rank(source_partner, target_company, "supplier", partner_cache)

        target_currency = target_company.currency_id
        source_currency = source_order.currency_id
        margin_multiplier = 1.0 + (self.margin_percentage / 100.0)

        order_lines = []
        skipped_products = []

        for line in source_order.order_line:
            try:
                target_product = self._get_or_create_product(
                    line.product_id, target_company, preloaded_products, product_cache, product_messages
                )
            except Exception as e:
                skipped_products.append({"product": line.product_id.name, "reason": str(e)})
                continue

            line_vals = self._prepare_order_line(
                line, target_product, target_company, source_currency, target_currency, margin_multiplier, "purchase"
            )
            order_lines.append((0, 0, line_vals))

        if not order_lines:
            raise UserError(_("No valid order lines could be created for company %s.") % target_company.name)

        # Set origin to sale order reference if available (optimized: simplified logic)
        if sale_order:
            origin = sale_order.name
        elif self.source_so_id:
            origin = self.source_so_id.name
        elif self.source_po_id:
            origin = _("From %s via Inter-Company") % self.source_po_id.name
        else:
            origin = _("Inter-Company Transfer")

        po_vals = {
            "partner_id": source_partner.id,
            "company_id": target_company.id,
            "currency_id": target_currency.id,
            "date_order": source_order.date_order,
            "date_planned": source_order.date_planned if hasattr(source_order, 'date_planned') else fields.Datetime.now(),
            "order_line": order_lines,
            "state": self.po_state,
            "is_inter_company_po": True,
            "origin": origin,
        }
        
        # Link to sale order if provided (this is the main reference)
        # Optimized: unified logic for sale_order and source_so_id
        final_sale_order = sale_order or self.source_so_id
        if final_sale_order:
            po_vals["source_inter_company_so_id"] = final_sale_order.id
            # Set partner_ref to sale order reference (S0088, S0089, etc.)
            # This follows the selling company's reference order
            # Only if keep_partner_ref_empty is not checked
            if not self.keep_partner_ref_empty:
                po_vals["partner_ref"] = final_sale_order.name
        
        # Keep link to source PO for traceability (if exists)
        if self.source_po_id:
            po_vals["source_inter_company_po_id"] = self.source_po_id.id

        new_po = self.env["purchase.order"].with_company(target_company).create(po_vals)

        if skipped_products:
            message_body = _("Some products were skipped:\n") + "\n".join(
                _("- %s: %s") % (item["product"], item["reason"]) for item in skipped_products
            )
            new_po.message_post(body=message_body)

        return new_po, skipped_products

    def _create_sale_order(self, target_company, partner_cache=None):
        """
        Create sale order in source company (as supplier) to target company.
        Optimized: uses unified methods and caches.
        """
        source_order = self.source_po_id or self.source_so_id
        if not source_order:
            raise UserError(_("No source order (PO or SO) specified."))
        
        source_company = self.source_company_id

        target_partner = target_company.partner_id
        if not target_partner:
            raise UserError(_("Target company '%s' does not have a partner configured.") % target_company.name)

        partner_cache = partner_cache or {}
        
        self._ensure_partner_rank(target_partner, source_company, "customer", partner_cache)

        target_currency = target_company.currency_id
        source_currency = source_order.currency_id
        margin_multiplier = 1.0 + (self.margin_percentage / 100.0)

        sale_order_lines = []
        for source_line in source_order.order_line:
            source_product = source_line.product_id.with_company(source_company)
            line_vals = self._prepare_order_line(
                source_line, source_product, source_company, source_currency, target_currency, margin_multiplier, "sale"
            )
            sale_order_lines.append((0, 0, line_vals))

        origin = _("From %s via Inter-Company") % source_order.name
        return self.env["sale.order"].with_company(source_company).create({
            "partner_id": target_partner.id,
            "company_id": source_company.id,
            "currency_id": target_currency.id,
            "date_order": fields.Datetime.now(),
            "order_line": sale_order_lines,
            "state": "draft",
            "origin": origin,
        })

    def action_confirm(self):
        """
        Create purchase orders for selected companies.
        Optimized: preloads data and uses bulk operations.
        """
        self.ensure_one()

        if not self.target_company_ids:
            raise UserError(_("Please select at least one target company."))

        # Initialize all caches
        product_cache = {}
        partner_cache = {}
        product_messages = []

        created_pos = []
        errors = []

        # Determine source order (PO or SO)
        source_order = self.source_po_id or self.source_so_id
        if not source_order:
            raise UserError(_("No source order (PO or SO) specified."))

        # Preload products for all target companies (bulk optimization)
        preloaded_products_by_company = {}
        for target_company in self.target_company_ids:
            preloaded_products_by_company[target_company.id] = self._preload_products(
                source_order, target_company
            )

        for target_company in self.target_company_ids:
            try:
                with self.env.cr.savepoint():
                    # Create sale order first if enabled and not coming from SO
                    sale_order = None
                    if self.create_sale_order and not self.source_so_id:
                        try:
                            sale_order = self._create_sale_order(target_company, partner_cache)
                            if sale_order and self.source_po_id:
                                self.source_po_id.message_post(
                                    body=_("Sale order created for %s: %s") % (target_company.name, sale_order.name)
                                )
                        except Exception as e:
                            errors.append(_("Sale order creation failed for %s: %s") % (target_company.name, str(e)))
                    elif self.source_so_id:
                        # When coming from SO, use it directly
                        sale_order = self.source_so_id
                    
                    # Create purchase order and link to sale order
                    new_po, skipped = self._create_purchase_order(
                        target_company,
                        sale_order=sale_order,
                        preloaded_products=preloaded_products_by_company.get(target_company.id),
                        product_cache=product_cache,
                        product_messages=product_messages,
                        partner_cache=partner_cache,
                    )
                    created_pos.append(new_po)
                    
                    if sale_order:
                        new_po.message_post(
                            body=_("Linked to sale order: %s") % sale_order.name
                        )
            except Exception as e:
                errors.append(_("Failed to create PO for %s: %s") % (target_company.name, str(e)))
                continue

        # Batch create product messages (optimized: try bulk first, fallback to individual)
        if product_messages:
            try:
                self.env['mail.message'].create(product_messages)
            except Exception:
                # Fallback: create messages individually if bulk fails
                for msg in product_messages:
                    try:
                        self.env['mail.message'].create(msg)
                    except Exception:
                        pass  # Skip failed messages silently

        # Prepare result message (optimized: use list comprehension)
        if created_pos:
            message_parts = [_("Successfully created %d purchase order(s):") % len(created_pos)]
            message_parts.extend(
                _("- %s (Company: %s)") % (po.name, po.company_id.name) for po in created_pos
            )
            
            if errors:
                message_parts.append(_("\n\nErrors encountered:"))
                message_parts.extend(_("- %s") % error for error in errors)
            
            # Return action that closes wizard and shows auto-dismissing notification
            # We use a custom client action that closes the wizard and displays notification
            # The notification will auto-dismiss after few seconds (sticky=False)
            return {
                "type": "ir.actions.client",
                "tag": "close_wizard_and_notify",
                "params": {
                    "title": _("Inter-Company Transfer"),
                    "message": "\n".join(message_parts),
                    "type": "success" if not errors else "warning",
                    "sticky": False,  # Auto-dismiss after few seconds (Odoo default)
                },
            }
        else:
            raise UserError(_("Failed to create any purchase orders.\n\nErrors:\n%s") % "\n".join(errors))
