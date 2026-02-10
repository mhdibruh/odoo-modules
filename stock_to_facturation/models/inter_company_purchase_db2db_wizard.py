# -*- coding: utf-8 -*-
"""
DB to DB Purchase Order Transfer Wizard.
Sends confirmed PO from source DB to target DB for invoicing/taxes.
No Sale Order creation, no margin - exact copy of source PO.
Optimized for 70,000+ lines with batch processing.
"""
import logging
import time

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

from .db2db_connector import DB2DBRPCConnector

_logger = logging.getLogger(__name__)


class InterCompanyPurchaseDB2DBWizard(models.TransientModel):
    """
    Transient wizard for transferring Purchase Orders between databases.
    Creates an exact copy of the PO in the target database via XML-RPC.
    """
    _name = "inter.company.purchase.db2db.wizard"
    _description = "DB to DB Purchase Order Transfer Wizard"

    # -------------------------------------------------------------------------
    # Source Fields
    # -------------------------------------------------------------------------
    source_po_id = fields.Many2one(
        "purchase.order",
        string="Source Purchase Order",
        required=True,
        readonly=True,
        ondelete="cascade",
        help="The purchase order to send to the target database"
    )
    source_company_id = fields.Many2one(
        "res.company",
        string="Source Company",
        required=True,
        readonly=True,
        help="Company from which the PO originates"
    )

    # -------------------------------------------------------------------------
    # Target Fields
    # -------------------------------------------------------------------------
    target_db_id = fields.Many2one(
        "db2db.connection",
        string="Target Database",
        required=True,
        domain="[('active', '=', True)]",
        help="Select the target database connection"
    )
    target_company_id = fields.Integer(
        string="Target Company ID",
        required=True,
        help="Company ID in the target database where the PO will be created"
    )

    # -------------------------------------------------------------------------
    # Options
    # -------------------------------------------------------------------------
    keep_partner_ref_empty = fields.Boolean(
        string="Leave Partner Reference Empty",
        default=False,
        help="If checked, the Partner Reference field will remain empty"
    )
    price_is_ttc = fields.Boolean(
        string="Source Price is TTC",
        default=False,
        help=(
            "If checked, the source price is considered as TTC (tax included) and "
            "will be converted to HT for the target PO using the line taxes. "
            "If not checked, the source price is assumed to be HT."
        ),
    )

    # -------------------------------------------------------------------------
    # Result Fields
    # -------------------------------------------------------------------------
    result_message = fields.Text(
        string="Result",
        readonly=True,
        help="Execution result message"
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("done", "Done"),
            ("error", "Error"),
        ],
        string="Status",
        default="draft",
        readonly=True,
        help="Wizard execution status"
    )

    @api.model
    def default_get(self, fields_list):
        """Set default values when wizard is opened."""
        res = super().default_get(fields_list)
        
        # Auto-select the only active connection if there's exactly one
        if 'target_db_id' in fields_list and not res.get('target_db_id'):
            # Optimized: limit search to active connections only
            connections = self.env['db2db.connection'].search([('active', '=', True)], limit=100)
            if len(connections) == 1:
                res['target_db_id'] = connections.id
                # Also set default company if available
                if connections.default_target_company_id:
                    res['target_company_id'] = connections.default_target_company_id
        
        return res

    @api.onchange("target_db_id")
    def _onchange_target_db_id(self):
        """Set default target company from connection config."""
        if self.target_db_id and self.target_db_id.default_target_company_id:
            self.target_company_id = self.target_db_id.default_target_company_id

    @api.constrains("source_po_id")
    def _check_source_po(self):
        """Validate source PO is confirmed and has lines."""
        for wizard in self:
            if wizard.source_po_id:
                if wizard.source_po_id.state not in ("purchase", "done"):
                    raise ValidationError(_(
                        "Only confirmed purchase orders (Purchase Order or Done state) "
                        "can be sent to another database."
                    ))
                if not wizard.source_po_id.order_line:
                    raise ValidationError(_(
                        "Purchase order must have at least one line."
                    ))

    def action_confirm(self):
        """
        Execute the DB to DB transfer.
        Creates an exact copy of the PO in the target database.
        Production-ready with comprehensive validation and error handling.
        
        Returns:
            dict: Notification action with result
        """
        self.ensure_one()
        
        # Comprehensive input validation
        if not self.source_po_id:
            raise UserError(_("No source purchase order specified."))
        if not self.target_db_id:
            raise UserError(_("No target database selected."))
        if not self.target_company_id or self.target_company_id <= 0:
            raise UserError(_("Invalid target company ID. Must be a positive integer."))
        
        source_po = self.source_po_id
        
        # Validate source PO state and content
        if source_po.state not in ("purchase", "done"):
            raise UserError(_(
                "Only confirmed purchase orders (Purchase Order or Done state) "
                "can be transferred. Current state: %s"
            ) % source_po.state)
        
        if not source_po.order_line:
            raise UserError(_("Purchase order has no lines to transfer."))
        
        # Validate line count to prevent memory issues
        line_count = len(source_po.order_line)
        if line_count > 100000:
            raise UserError(_(
                "Purchase order has too many lines (%d). "
                "Maximum supported: 100,000 lines. "
                "Please split the order or contact support."
            ) % line_count)
        
        # Validate connection is active
        if not self.target_db_id.active:
            raise UserError(_("Selected database connection is not active."))
        
        _logger.info(
            "Starting DB2DB transfer: PO %s (%d lines) -> DB %s (Company %s)",
            source_po.name, line_count, self.target_db_id.db_name, self.target_company_id
        )
        
        connector = None
        try:
            # Initialize connector with validation
            connector = DB2DBRPCConnector(self.target_db_id)
            
            # Test authentication before proceeding
            try:
                connector.authenticate()
            except Exception as auth_error:
                _logger.error("Authentication failed: %s", str(auth_error))
                raise UserError(_(
                    "Failed to authenticate with target database.\n\n"
                    "Please check:\n"
                    "- Connection settings are correct\n"
                    "- Target database is accessible\n"
                    "- User credentials are valid\n\n"
                    "Error: %s"
                ) % str(auth_error))
            
            # Execute transfer
            result = self._execute_transfer(connector, source_po)
            
            # Update wizard state
            self.write({
                "state": "done",
                "result_message": result["message"],
            })
            
            # Update source PO tracking fields
            source_po.write({
                "db2db_sent": True,
                "db2db_target_reference": result["target_po_name"],
                "db2db_last_send_date": fields.Datetime.now(),
            })
            
            # Post message on source PO
            source_po.message_post(
                body=_("Purchase Order sent to database '%s': %s") % (
                    self.target_db_id.db_name,
                    result["target_po_name"]
                ),
                message_type="notification",
            )
            
            _logger.info("DB2DB transfer completed successfully: %s -> %s",
                        source_po.name, result["target_po_name"])
            
            # Return success notification
            return {
                "type": "ir.actions.client",
                "tag": "close_wizard_and_notify",
                "params": {
                    "title": _("DB to DB Transfer"),
                    "message": result["message"],
                    "type": "success",
                    "sticky": False,
                },
            }
            
        except Exception as e:
            error_msg = str(e)
            _logger.error("DB2DB transfer failed: %s", error_msg)
            
            self.write({
                "state": "error",
                "result_message": error_msg,
            })
            
            raise UserError(_("Transfer failed: %s") % error_msg)
        finally:
            # Cleanup: Clear caches to free memory
            if connector:
                try:
                    connector.clear_caches()
                except Exception:
                    pass  # Ignore cleanup errors

    def _execute_transfer(self, connector, source_po):
        """
        Execute the actual transfer to target database.
        Optimized for large volumes (70,000+ lines) with memory efficiency.
        
        Args:
            connector: DB2DBRPCConnector instance
            source_po: Source purchase.order record
            
        Returns:
            dict: Result with 'target_po_name', 'target_po_id', 'message'
        """
        import time
        start_time = time.time()
        
        # Phase 1: Collect all data from source PO (memory-efficient)
        line_count = len(source_po.order_line)
        _logger.info(
            "Phase 1: Collecting data from source PO %s (%d lines)",
            source_po.name, line_count
        )
        
        # Validate line count to prevent memory issues
        if line_count > 100000:
            _logger.warning(
                "Very large PO detected (%d lines). This may take significant time.",
                line_count
            )
        
        partner_data = self._prepare_partner_data(source_po.partner_id)
        lines_data = self._prepare_lines_data(source_po)
        
        phase1_time = time.time() - start_time
        _logger.info("Phase 1 completed in %.2f seconds", phase1_time)
        
        # Extract unique identifiers for batch preloading
        barcodes = set()
        default_codes = set()
        tax_names = set()
        uom_names = set()
        
        for line_data in lines_data:
            if line_data["product"].get("barcode"):
                barcodes.add(line_data["product"]["barcode"])
            if line_data["product"].get("default_code"):
                default_codes.add(line_data["product"]["default_code"])
            for tax in line_data.get("taxes", []):
                tax_names.add(tax.get("name"))
            if line_data.get("uom_name"):
                uom_names.add(line_data["uom_name"])
        
        # Phase 2: Preload data from target DB (batch optimization)
        phase2_start = time.time()
        _logger.info(
            "Phase 2: Preloading data from target database "
            "(%d products, %d taxes, %d UoMs)",
            len(barcodes) + len(default_codes), len(tax_names), len(uom_names)
        )
        
        try:
            connector.preload_partners(
                vats=[partner_data.get("vat")] if partner_data.get("vat") else None,
                names=[partner_data.get("name")] if partner_data.get("name") else None,
            )
            connector.preload_products(
                barcodes=barcodes if barcodes else None,
                default_codes=default_codes if default_codes else None,
            )
            connector.preload_taxes(
                tax_names=tax_names if tax_names else None,
                company_id=self.target_company_id,
            )
            connector.preload_uoms(uom_names)
        except Exception as e:
            _logger.warning("Error during preload phase (continuing anyway): %s", str(e))
            # Continue - individual lookups will handle missing cache entries
        
        phase2_time = time.time() - phase2_start
        _logger.info("Phase 2 completed in %.2f seconds", phase2_time)
        
        # Phase 3: Find or create partner
        _logger.info("Phase 3: Resolving partner")
        target_partner_id = connector.find_or_create_partner(partner_data)
        
        # Phase 4: Prepare order lines (batch processing with progress tracking)
        phase4_start = time.time()
        _logger.info("Phase 4: Preparing %d order lines", len(lines_data))
        
        order_lines = []
        errors = []
        processed = 0
        
        # Process in chunks for very large datasets to show progress
        chunk_size = max(1000, line_count // 10)  # Log progress every 10% or 1000 lines
        
        for idx, line_data in enumerate(lines_data):
            try:
                line_vals = self._prepare_target_line(
                    connector, line_data, self.target_company_id
                )
                order_lines.append(line_vals)
                processed += 1
                
                # Log progress for large datasets
                if (idx + 1) % chunk_size == 0:
                    progress = ((idx + 1) / line_count) * 100
                    _logger.info(
                        "Progress: %d/%d lines processed (%.1f%%)",
                        idx + 1, line_count, progress
                    )
            except Exception as e:
                error_msg = str(e)[:200]  # Truncate long error messages
                errors.append(_("Line %d (%s): %s") % (
                    idx + 1,
                    line_data["product"].get("name", "Unknown")[:50],
                    error_msg
                ))
                _logger.warning("Error processing line %d: %s", idx + 1, error_msg)
        
        phase4_time = time.time() - phase4_start
        _logger.info(
            "Phase 4 completed in %.2f seconds: %d/%d lines successful, %d errors",
            phase4_time, processed, line_count, len(errors)
        )
        
        if not order_lines:
            raise UserError(_(
                "No valid lines could be prepared for transfer.\n\n"
                "Errors encountered: %d\n"
                "Please check the logs for details."
            ) % len(errors))
        
        # Phase 5: Find currency
        currency_name = source_po.currency_id.name
        target_currency_id = connector.find_currency(currency_name)
        if not target_currency_id:
            _logger.warning("Currency %s not found in target, using default", currency_name)
        
        # Phase 6: Create PO in target database
        _logger.info("Phase 5: Creating PO in target database")
        
        # Format dates in Odoo format: YYYY-MM-DD HH:MM:SS (not ISO format)
        date_order_str = False
        if source_po.date_order:
            # Convert datetime to Odoo format: YYYY-MM-DD HH:MM:SS
            date_order_str = source_po.date_order.strftime("%Y-%m-%d %H:%M:%S")
        
        date_planned_str = False
        if source_po.date_planned:
            # Convert datetime to Odoo format: YYYY-MM-DD HH:MM:SS
            date_planned_str = source_po.date_planned.strftime("%Y-%m-%d %H:%M:%S")
        
        po_data = {
            "partner_id": target_partner_id,
            "company_id": self.target_company_id,
            "date_order": date_order_str,
            "date_planned": date_planned_str,
            "origin": _("From %s (DB2DB)") % source_po.name,
            "notes": source_po.notes or False,
            "state": "draft",  # Always create as draft, confirm manually if needed
        }
        
        if target_currency_id:
            po_data["currency_id"] = target_currency_id
        
        if not self.keep_partner_ref_empty and source_po.partner_ref:
            po_data["partner_ref"] = source_po.partner_ref
        
        # Phase 6: Create PO in target database
        phase6_start = time.time()
        _logger.info("Phase 6: Creating PO with %d lines in target database", len(order_lines))
        
        try:
            result = connector.create_purchase_order(po_data, order_lines)
        except Exception as e:
            _logger.error("Failed to create PO in target database: %s", str(e))
            raise UserError(_(
                "Failed to create Purchase Order in target database.\n\n"
                "Error: %s\n\n"
                "Please check:\n"
                "- Target database connectivity\n"
                "- User permissions in target database\n"
                "- Target database logs"
            ) % str(e))
        
        phase6_time = time.time() - phase6_start
        total_time = time.time() - start_time
        
        _logger.info(
            "Transfer completed successfully in %.2f seconds "
            "(Phase 6: %.2fs). PO: %s",
            total_time, phase6_time, result["name"]
        )
        
        # Prepare result message with performance metrics
        message_parts = [
            _("Purchase Order created successfully: %s") % result["name"],
            _("Target Database: %s") % self.target_db_id.db_name,
            _("Target Company ID: %s") % self.target_company_id,
            _("Lines transferred: %d/%d") % (len(order_lines), line_count),
            _("Transfer time: %.1f seconds") % total_time,
        ]
        
        if errors:
            message_parts.append(_("\n⚠ Warnings (%d lines skipped):") % len(errors))
            message_parts.extend(errors[:10])  # Limit displayed errors
            if len(errors) > 10:
                message_parts.append(_("... and %d more (check logs)") % (len(errors) - 10))
        
        return {
            "target_po_id": result["id"],
            "target_po_name": result["name"],
            "message": "\n".join(message_parts),
        }

    def _prepare_partner_data(self, partner):
        """
        Prepare partner data for transfer.
        
        Args:
            partner: res.partner record
            
        Returns:
            dict: Partner data for find_or_create
        """
        return {
            "name": partner.name,
            "vat": partner.vat or False,
            "email": partner.email or False,
            "phone": partner.phone or False,
            "is_company": partner.is_company,
            "street": partner.street or False,
            "city": partner.city or False,
            "zip": partner.zip or False,
            "country_id": partner.country_id.id if partner.country_id else False,
        }

    def _prepare_lines_data(self, source_po):
        """
        Prepare all lines data from source PO.
        Optimized for batch processing.
        
        Args:
            source_po: purchase.order record
            
        Returns:
            list: List of line data dicts
        """
        lines_data = []
        
        for line in source_po.order_line:
            product = line.product_id
            
            # Product data
            product_data = {
                "name": product.name,
                "barcode": product.barcode or False,
                "default_code": product.default_code or False,
                "type": product.type,
                "list_price": product.list_price,
                "standard_price": product.standard_price,
                "uom_id": product.uom_id.id,
                "uom_po_id": product.uom_po_id.id if product.uom_po_id else product.uom_id.id,
                # Descriptions (safe scalar fields)
                "description": product.description or False,
                "description_purchase": product.description_purchase or False,
                "description_sale": product.description_sale or False,
            }
            
            # Product-level supplier taxes (for product creation in target DB)
            product_supplier_taxes = []
            for tax in product.supplier_taxes_id:
                product_supplier_taxes.append(
                    {
                        "name": tax.name,
                        "amount": tax.amount,
                        "amount_type": tax.amount_type,
                        "type_tax_use": tax.type_tax_use,
                    }
                )
            if product_supplier_taxes:
                product_data["supplier_taxes"] = product_supplier_taxes
            
            # Tax data
            taxes_data = []
            for tax in line.taxes_id:
                taxes_data.append({
                    "name": tax.name,
                    "amount": tax.amount,
                    "amount_type": tax.amount_type,
                    "type_tax_use": tax.type_tax_use,
                })
            
            lines_data.append({
                "product": product_data,
                "name": line.name,
                "product_qty": line.product_qty,
                "price_unit": line.price_unit,
                "uom_name": line.product_uom.name,
                "date_planned": line.date_planned.strftime("%Y-%m-%d %H:%M:%S") if line.date_planned else False,
                "taxes": taxes_data,
            })
        
        return lines_data

    def _prepare_target_line(self, connector, line_data, company_id):
        """
        Prepare a single order line for target database.
        
        Args:
            connector: DB2DBRPCConnector instance
            line_data: dict with line data from _prepare_lines_data
            company_id: Target company ID
            
        Returns:
            dict: Order line values for target PO
        """
        # Find or create product
        product_id = connector.find_or_create_product(
            line_data["product"], company_id
        )
        
        # Find UoM
        uom_id = connector.find_uom(line_data["uom_name"])
        if not uom_id:
            _logger.warning("UoM '%s' not found, product default will be used",
                          line_data["uom_name"])
        
        # Find or create taxes
        tax_ids = []
        for tax_data in line_data.get("taxes", []):
            tax_id = connector.find_or_create_tax(tax_data, company_id)
            if tax_id:
                tax_ids.append(tax_id)
        
        # Build line values
        # Convert date_planned from ISO format to Odoo format if it's a string
        date_planned = line_data.get("date_planned")
        if date_planned:
            if isinstance(date_planned, str):
                # If it's already a string in ISO format, convert to Odoo format
                if 'T' in date_planned:
                    # ISO format: 2026-01-29T14:27:57 -> Odoo format: 2026-01-29 14:27:57
                    date_planned = date_planned.replace('T', ' ')
                # If it's already in Odoo format, use as-is
            elif hasattr(date_planned, 'strftime'):
                # If it's a datetime object, format it
                date_planned = date_planned.strftime("%Y-%m-%d %H:%M:%S")
        else:
            date_planned = False
        
        # Handle price: HT vs TTC
        price_unit = line_data["price_unit"]
        if self.price_is_ttc and line_data.get("taxes"):
            # Convert TTC -> HT using simple percentage taxes
            total_rate = 0.0
            for tax in line_data["taxes"]:
                if tax.get("amount_type") == "percent":
                    total_rate += (tax.get("amount") or 0.0) / 100.0
            if total_rate > 0:
                try:
                    price_unit = price_unit / (1.0 + total_rate)
                except Exception:
                    # Fallback: keep original price if any issue
                    price_unit = line_data["price_unit"]

        line_vals = {
            "product_id": product_id,
            "name": line_data["name"],
            "product_qty": line_data["product_qty"],
            "price_unit": price_unit,
            "date_planned": date_planned,
        }
        
        if uom_id:
            line_vals["product_uom"] = uom_id
        
        if tax_ids:
            line_vals["taxes_id"] = [(6, 0, tax_ids)]
        
        return line_vals
