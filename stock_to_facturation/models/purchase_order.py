# -*- coding: utf-8 -*-
"""
Purchase Order extension for DB-to-DB transfers.
Adds tracking fields and action button for external database transfers.
"""
from odoo import fields, models, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    # -------------------------------------------------------------------------
    # DB to DB Transfer Fields
    # -------------------------------------------------------------------------
    db2db_sent = fields.Boolean(
        string="Sent to External DB",
        default=False,
        readonly=True,
        copy=False,
        help="Indicates if this PO has been sent to an external database",
    )
    db2db_target_reference = fields.Char(
        string="External DB Reference",
        readonly=True,
        copy=False,
        help="Reference of the PO created in the target database",
    )
    db2db_last_send_date = fields.Datetime(
        string="Last DB2DB Send Date",
        readonly=True,
        copy=False,
        help="Date and time of the last DB2DB transfer",
    )

    # -------------------------------------------------------------------------
    # Actions - DB to DB Transfer
    # -------------------------------------------------------------------------
    def action_open_db2db_wizard(self):
        """
        Open the wizard to send this PO to an external database.
        This method is for transfers between different Odoo databases.
        Creates an exact copy of the PO (same prices, no margin, no SO creation).
        """
        self.ensure_one()
        if self.state not in ["purchase", "done"]:
            raise UserError(
                _("Only confirmed purchase orders can be sent to another database.")
            )
        if not self.order_line:
            raise UserError(_("Purchase order must have at least one line."))

        # Check if DB2DB connections exist
        connection_count = self.env["db2db.connection"].search_count(
            [("active", "=", True)]
        )
        if not connection_count:
            raise UserError(_(
                "No active DB connections configured. "
                "Please configure a connection in Settings > Technical > DB Connections."
            ))

        # Auto-select connection if there's only one active
        connections = self.env["db2db.connection"].search([("active", "=", True)])
        wizard_vals = {
            "source_po_id": self.id,
            "source_company_id": self.company_id.id,
        }
        if len(connections) == 1:
            wizard_vals["target_db_id"] = connections.id
            if connections.default_target_company_id:
                wizard_vals["target_company_id"] = connections.default_target_company_id
        
        wizard = self.env["inter.company.purchase.db2db.wizard"].create(wizard_vals)
        return {
            "name": _("Send to External Database"),
            "type": "ir.actions.act_window",
            "res_model": "inter.company.purchase.db2db.wizard",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
            "context": self.env.context,
        }
