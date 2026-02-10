from odoo import models, fields, api
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)

class ResUsers(models.Model):
    _inherit = 'res.users'

    allowed_warehouse_ids = fields.Many2many(
        'stock.warehouse',
        string='Warehouses',
        help='Warehouses this user has access to.',
        domain="[('is_assigned', '=', False)]"  # Exclude already assigned warehouses
    )

    @api.model
    def create(self, vals):
        """
        Override create method to handle initial warehouse assignment and log the 'assign' action.
        """
        try:
            user = super(ResUsers, self).create(vals)

            if 'allowed_warehouse_ids' in vals:
                # Log the initial 'Assign' action for warehouses assigned during user creation
                for warehouse_id in vals['allowed_warehouse_ids'][0][2]:  # Format [(6, 0, [ids])]
                    warehouse = self.env['stock.warehouse'].browse(warehouse_id)
                    warehouse.is_assigned = True  # Mark as assigned
                    self.env['warehouse.access.log'].create({
                        'user_id': user.id,
                        'warehouse_id': warehouse.id,
                        'action': 'assign',
                        'notes': f"Warehouse '{warehouse.name}' assigned to user '{user.name}'."
                    })

            return user
        except Exception as e:
            _logger.error(f"Failed to create user with warehouses: {e}")
            raise UserError("An error occurred while creating the user. Please check the logs for details.")

    def write(self, vals):
        """
        Override write method to handle:
        - 'grant' for newly assigned warehouses.
        - 'revoke' for removed warehouses.
        - Prevent duplicate log entries.
        """
        try:
            old_warehouses = {user.id: set(user.allowed_warehouse_ids.ids) for user in self}
            result = super(ResUsers, self).write(vals)

            if 'allowed_warehouse_ids' in vals:
                for user in self:
                    new_warehouses = set(user.allowed_warehouse_ids.ids)
                    old_warehouse_ids = old_warehouses[user.id]

                    granted_warehouses = new_warehouses - old_warehouse_ids
                    revoked_warehouses = old_warehouse_ids - new_warehouses

                    # Handle 'Grant' logs
                    for warehouse_id in granted_warehouses:
                        warehouse = self.env['stock.warehouse'].browse(warehouse_id)
                        warehouse.is_assigned = True  # Mark as assigned
                        # Prevent duplicate logs
                        if not self.env['warehouse.access.log'].search([
                            ('user_id', '=', user.id),
                            ('warehouse_id', '=', warehouse.id),
                            ('action', '=', 'grant')
                        ]):
                            self.env['warehouse.access.log'].create({
                                'user_id': user.id,
                                'warehouse_id': warehouse.id,
                                'action': 'grant',
                                'notes': f"Warehouse '{warehouse.name}' granted to user '{user.name}'."
                            })

                    # Handle 'Revoke' logs
                    for warehouse_id in revoked_warehouses:
                        warehouse = self.env['stock.warehouse'].browse(warehouse_id)
                        warehouse.is_assigned = False  # Mark as unassigned
                        # Prevent duplicate logs
                        if not self.env['warehouse.access.log'].search([
                            ('user_id', '=', user.id),
                            ('warehouse_id', '=', warehouse.id),
                            ('action', '=', 'revoke')
                        ]):
                            self.env['warehouse.access.log'].create({
                                'user_id': user.id,
                                'warehouse_id': warehouse.id,
                                'action': 'revoke',
                                'notes': f"Warehouse '{warehouse.name}' revoked from user '{user.name}'."
                            })

            return result
        except Exception as e:
            _logger.error(f"Failed to update user warehouses: {e}")
            raise UserError("An error occurred while updating the user's warehouse access. Please check the logs for details.")

    def set_warehouse_access(self, user_id, warehouse_ids):
        """
        Assign or update warehouse access for a specific user.
        """
        try:
            user = self.browse(user_id)
            if not user:
                raise UserError("User not found.")

            # Ensure no warehouse is already assigned
            new_warehouses = self.env['stock.warehouse'].browse(warehouse_ids)
            for warehouse in new_warehouses:
                if warehouse.is_assigned and warehouse.id not in user.allowed_warehouse_ids.ids:
                    raise UserError(f"Warehouse '{warehouse.name}' is already assigned to another user.")

            # Assign warehouses
            user.allowed_warehouse_ids = [(6, 0, warehouse_ids)]

            # Log access grant
            for warehouse in new_warehouses:
                warehouse.is_assigned = True
                self.env['warehouse.access.log'].create({
                    'user_id': user.id,
                    'warehouse_id': warehouse.id,
                    'action': 'grant',
                    'notes': f"Access granted to warehouse '{warehouse.name}' for user '{user.name}'."
                })
        except Exception as e:
            _logger.error(f"Failed to set warehouse access for user {user_id}: {e}")
            raise UserError("An error occurred while setting warehouse access. Please check the logs for details.")
