# -*- coding: utf-8 -*-
from odoo import fields, models, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    inter_company_po_ids = fields.One2many(
        "purchase.order",
        "source_inter_company_po_id",
        string="Inter-Company Purchase Orders",
        help="Purchase orders created from this order for other companies",
    )
    source_inter_company_po_id = fields.Many2one(
        "purchase.order",
        string="Source Inter-Company PO",
        help="Original purchase order from which this inter-company PO was created",
        ondelete="set null",
        copy=False,
    )
    source_inter_company_so_id = fields.Many2one(
        "sale.order",
        string="Source Inter-Company Sale Order",
        help="Sale order in source company from which this inter-company PO was created",
        ondelete="set null",
        copy=False,
    )
    is_inter_company_po = fields.Boolean(
        string="Is Inter-Company PO",
        default=False,
        help="Indicates if this purchase order was created from another company",
    )

    def action_open_inter_company_wizard(self):
        """
        Open the wizard to select target companies and configure inter-company transfer.
        Allows any confirmed purchase order to be sent to other companies.
        """
        self.ensure_one()
        if self.state not in ["purchase", "done"]:
            raise UserError(
                _("Only confirmed purchase orders can be sent to other companies.")
            )
        if not self.order_line:
            raise UserError(_("Purchase order must have at least one line."))

        wizard = self.env["inter.company.purchase.wizard"].create(
            {
                "source_po_id": self.id,
                "source_company_id": self.company_id.id,
            }
        )
        return {
            "name": _("Send to Company"),
            "type": "ir.actions.act_window",
            "res_model": "inter.company.purchase.wizard",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
            "context": self.env.context,
        }
