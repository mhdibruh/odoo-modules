# -*- coding: utf-8 -*-
"""
Wizard to select company from target database.
"""
import logging

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from .db2db_connector import DB2DBRPCConnector

_logger = logging.getLogger(__name__)


class DB2DBCompanySelector(models.TransientModel):
    """Wizard to select a company from target database."""
    _name = "db2db.company.selector"
    _description = "Select Company from Target Database"

    connection_id = fields.Many2one(
        "db2db.connection",
        string="Connection",
        required=True,
        readonly=True,
    )
    company_id = fields.Integer(
        string="Company ID",
        required=True,
        help="Company ID in the target database"
    )
    company_name = fields.Char(
        string="Company Name",
        readonly=True,
        help="Name of the selected company"
    )
    available_companies = fields.Text(
        string="Available Companies",
        readonly=True,
        help="List of available companies"
    )

    @api.model
    def default_get(self, fields_list):
        """Load companies when wizard opens."""
        res = super().default_get(fields_list)
        
        if self.env.context.get("active_model") == "db2db.connection":
            connection_id = self.env.context.get("active_id")
            if connection_id:
                connection = self.env["db2db.connection"].browse(connection_id)
                res["connection_id"] = connection_id
                
                # Load companies - optimized query with minimal fields
                try:
                    connector = DB2DBRPCConnector(connection)
                    connector.authenticate()
                    # Fast query: only fetch id and name, limit to reasonable number
                    companies = connector.search_read(
                        "res.company",
                        [],
                        ["id", "name"],
                        order="id",  # Order by ID (faster than name)
                        limit=100  # Limit to prevent slow queries
                    )
                    
                    if companies:
                        company_list = []
                        for company in companies:
                            # Clean company name: remove newlines and extra spaces
                            name = (company.get("name") or "").replace("\n", " ").replace("\r", " ").strip()
                            # Collapse multiple spaces to single space
                            name = " ".join(name.split())
                            # Simple format: ID: Name (on single line)
                            company_list.append(f"ID {company['id']}: {name}")
                        # Join with newlines for display
                        res["available_companies"] = "\n".join(company_list)
                    else:
                        res["available_companies"] = _("No companies found in target database.")
                except Exception as e:
                    res["available_companies"] = _("Error loading companies: %s") % str(e)
        
        return res

    @api.onchange("company_id")
    def _onchange_company_id(self):
        """Update company name when ID changes - optimized query."""
        if self.company_id and self.connection_id:
            try:
                connector = DB2DBRPCConnector(self.connection_id)
                connector.authenticate()
                # Fast query: direct ID lookup, only fetch name field
                companies = connector.search_read(
                    "res.company",
                    [("id", "=", self.company_id)],
                    ["name"],  # Only fetch name field
                    limit=1
                )
                if companies:
                    # Clean company name
                    name = (companies[0].get("name") or "").replace("\n", " ").replace("\r", " ").strip()
                    self.company_name = " ".join(name.split())
                else:
                    self.company_name = _("Company not found")
            except Exception as e:
                self.company_name = _("Error: %s") % str(e)

    def action_confirm(self):
        """Confirm selection and update connection."""
        self.ensure_one()
        if not self.company_id:
            raise UserError(_("Please select a company ID."))
        
        # Update the connection
        self.connection_id.write({
            "default_target_company_id": self.company_id
        })
        
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Company Selected"),
                "message": _("Company '%s' (ID: %s) has been set as default.") % (
                    self.company_name or _("Unknown"),
                    self.company_id
                ),
                "type": "success",
                "sticky": False,
            },
        }
