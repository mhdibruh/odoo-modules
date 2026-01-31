from odoo import models, fields


class MyModuleCategory(models.Model):
    _name = 'my.module.category'
    _description = 'My Module Category'

    name = fields.Char(string='Name', required=True)
    code = fields.Char(string='Code')


