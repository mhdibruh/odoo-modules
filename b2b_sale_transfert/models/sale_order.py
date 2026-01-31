# -*- coding: utf-8 -*-
from odoo import fields, models, _
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def action_open_inter_company_wizard_from_sale(self):
        """
        Open the wizard to create purchase orders from a sale order.
        When coming from a sale order, Create Sale Order should be disabled.
        """
        self.ensure_one()
        if self.state not in ["sale", "done"]:
            raise UserError(
                _("Only confirmed sale orders can be used to create purchase orders.")
            )
        if not self.order_line:
            raise UserError(_("Sale order must have at least one line."))

        wizard = self.env["inter.company.purchase.wizard"].create(
            {
                "source_so_id": self.id,
                "source_company_id": self.company_id.id,
                "create_sale_order": False,  # Disable sale order creation when coming from SO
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
