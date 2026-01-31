from odoo import models, fields


class CafParticipatingCountry(models.Model):
    _name = 'caf.participating.country'
    _description = 'CAF 2025 Participating Country'
    # Order by country then record id (simple, valid "order" clause)
    _order = 'country_id, id'

    country_id = fields.Many2one(
        'res.country',
        string='Country',
        required=True,
        ondelete='cascade',
    )
    fifa_code = fields.Char(string='FIFA Code', size=3)
    caf_group = fields.Selection([
        ('a', 'Group A'),
        ('b', 'Group B'),
        ('c', 'Group C'),
        ('d', 'Group D'),
        ('e', 'Group E'),
        ('f', 'Group F'),
    ], string='CAF Group')
    is_host = fields.Boolean(string='Host Nation')
    head_coach = fields.Char(string='Head Coach')
    caf_rank = fields.Integer(string='CAF Rank')
    world_rank = fields.Integer(string='World Rank')
    home_stadium = fields.Char(string='Home Stadium')
    knockout_stage = fields.Selection([
        ('group', 'Group Stage'),
        ('round16', 'Round of 16'),
        ('quarter', 'Quarter-final'),
        ('semi', 'Semi-final'),
        ('final', 'Final'),
        ('winner', 'Winner'),
    ], string='Best Stage Reached')
    notes = fields.Text(string='Notes')


