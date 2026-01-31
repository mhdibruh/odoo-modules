from odoo import models, fields, api
from odoo.exceptions import ValidationError


class CAFTournament(models.Model):
    _name = 'caf.tournament'
    _description = 'CAF Tournament'

    name = fields.Char(required=True)
    group_ids = fields.One2many('caf.group', 'tournament_id', string='Groups')
    total_matches_played = fields.Integer(string='Matches Played', compute='_compute_stats', store=True)
    teams_participating = fields.Integer(string='Teams Participating', compute='_compute_stats', store=True)
    goals_scored = fields.Integer(string='Goals Scored', compute='_compute_stats', store=True)
    best_team_id = fields.Many2one('caf.team', string='Best Team', compute='_compute_stats', store=True)

    @api.constrains('group_ids')
    def _check_tournament_groups_limit(self):
        for rec in self:
            if rec.group_ids and len(rec.group_ids) > 4:
                raise ValidationError('A tournament can have at most 4 groups')

    @api.depends('group_ids.match_ids.score_a', 'group_ids.match_ids.score_b', 'group_ids.membership_ids.points')
    def _compute_stats(self):
        for tour in self:
            matches = tour.mapped('group_ids.match_ids')
            played = 0
            goals = 0
            for m in matches:
                if m.score_a is None or m.score_b is None:
                    continue
                played += 1
                goals += (m.score_a or 0) + (m.score_b or 0)
            # collect teams and their points
            team_points = {}
            for g in tour.group_ids:
                for mt in g.membership_ids:
                    tid = mt.team_id.id
                    team_points[tid] = team_points.get(tid, 0) + (mt.points or 0)
            tour.total_matches_played = played
            tour.goals_scored = goals
            tour.teams_participating = len(team_points)
            # best team
            if team_points:
                best_tid = max(team_points.items(), key=lambda x: x[1])[0]
                tour.best_team_id = best_tid
            else:
                tour.best_team_id = False


class CAFGroup(models.Model):
    _name = 'caf.group'
    _description = 'CAF Group'

    name = fields.Char(required=True)
    tournament_id = fields.Many2one('caf.tournament', string='Tournament')
    membership_ids = fields.One2many('caf.group.team', 'group_id', string='Teams')
    match_ids = fields.One2many('caf.match', 'group_id', string='Matches')

    teams_list = fields.Char(string='Teams (name - points)', compute='_compute_teams_list')

    def action_open_form(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'caf.group',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_delete_group(self):
        self.ensure_one()
        # Show confirmation dialog before deleting
        return {
            'type': 'ir.actions.act_window',
            'name': 'Confirm Delete',
            'res_model': 'caf.group',
            'view_mode': 'form',
            'target': 'new',
            'res_id': self.id,
            'context': {'default_id': self.id},
        }
    
    def action_confirm_delete(self):
        self.ensure_one()
        self.unlink()
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_back_to_groups(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'caf.group',
            'view_mode': 'kanban,tree,form',
            'target': 'current',
        }
    
    def action_open_add_team_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Add Team',
            'res_model': 'caf.add.team.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_group_id': self.id,
                'active_id': self.id,
                'active_ids': [self.id],
                'active_model': 'caf.group',
            },
        }
    
    def action_open_add_match_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Add Match',
            'res_model': 'caf.add.match.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_group_id': self.id,
                'active_id': self.id,
                'active_ids': [self.id],
                'active_model': 'caf.group',
            },
        }
    
    def action_edit(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'caf.group',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
            'flags': {'form': {'action_buttons': True, 'options': {'mode': 'edit'}}},
        }
    
    @api.model
    def _get_default_action_menu_items(self):
        return ['action_open_form', 'edit', 'action_delete_group']

    @api.depends('membership_ids.team_id.name', 'membership_ids.points')
    def _compute_teams_list(self):
        for group in self:
            lines = []
            # sort teams by points desc for nicer display
            for m in sorted(group.membership_ids, key=lambda r: (r.points or 0), reverse=True):
                name = m.team_id.name or ''
                pts = m.points or 0
                lines.append(f"{name} — {pts} pts")
            group.teams_list = '\n'.join(lines)


class CAFTeam(models.Model):
    _name = 'caf.team'
    _description = 'CAF Team'

    name = fields.Char(required=True)


class CAFGroupTeam(models.Model):
    _name = 'caf.group.team'
    _description = 'CAF Group Team (membership)'

    group_id = fields.Many2one('caf.group', required=True, ondelete='cascade')
    team_id = fields.Many2one('caf.team', required=True, string='Team', ondelete='cascade')

    played = fields.Integer(string='Played', compute='_compute_stats', store=True)
    won = fields.Integer(string='Won', compute='_compute_stats', store=True)
    draw = fields.Integer(string='Draw', compute='_compute_stats', store=True)
    lost = fields.Integer(string='Lost', compute='_compute_stats', store=True)
    goals_for = fields.Integer(string='Goals For', compute='_compute_stats', store=True)
    goals_against = fields.Integer(string='Goals Against', compute='_compute_stats', store=True)
    points = fields.Integer(string='Points', compute='_compute_stats', store=True)

    @api.depends('group_id.match_ids.score_a', 'group_id.match_ids.score_b', 'group_id.match_ids.team_a_id', 'group_id.match_ids.team_b_id')
    def _compute_stats(self):
        for rec in self:
            played = won = draw = lost = gf = ga = pts = 0
            matches = rec.group_id.match_ids
            for m in matches:
                # skip matches without scores
                if m.score_a is None or m.score_b is None:
                    continue
                # determine whether this team is team_a or team_b
                if m.team_a_id and m.team_a_id.id == rec.team_id.id:
                    played += 1
                    gf += m.score_a
                    ga += m.score_b
                    if m.score_a > m.score_b:
                        won += 1; pts += 3
                    elif m.score_a == m.score_b:
                        draw += 1; pts += 1
                    else:
                        lost += 1
                elif m.team_b_id and m.team_b_id.id == rec.team_id.id:
                    played += 1
                    gf += m.score_b
                    ga += m.score_a
                    if m.score_b > m.score_a:
                        won += 1; pts += 3
                    elif m.score_b == m.score_a:
                        draw += 1; pts += 1
                    else:
                        lost += 1
            rec.played = played
            rec.won = won
            rec.draw = draw
            rec.lost = lost
            rec.goals_for = gf
            rec.goals_against = ga
            rec.points = pts


class CAFMatch(models.Model):
    _name = 'caf.match'
    _description = 'CAF Match'

    group_id = fields.Many2one('caf.group', required=True)
    date = fields.Datetime()
    team_a_id = fields.Many2one('caf.team', string='Team A', required=True)
    team_b_id = fields.Many2one('caf.team', string='Team B', required=True)
    score_a = fields.Integer(string='Score A')
    score_b = fields.Integer(string='Score B')

    @api.constrains('team_a_id', 'team_b_id')
    def _check_teams_different(self):
        for rec in self:
            if rec.team_a_id and rec.team_b_id and rec.team_a_id == rec.team_b_id:
                raise ValidationError('Team A and Team B must be different')


class CAFAddTeamWizard(models.TransientModel):
    _name = 'caf.add.team.wizard'
    _description = 'Wizard to add a team to a group'

    group_id = fields.Many2one('caf.group', required=True)
    team_name = fields.Char(required=True)

    def action_create_team(self):
        self.ensure_one()
        # create or get existing team by name
        team = self.env['caf.team'].search([('name', '=', self.team_name)], limit=1)
        if not team:
            team = self.env['caf.team'].create({'name': self.team_name})
        # check membership limit
        if len(self.group_id.membership_ids) >= 4:
            raise ValidationError('A group can have at most 4 teams')
        # create membership
        self.env['caf.group.team'].create({
            'group_id': self.group_id.id,
            'team_id': team.id,
        })
        # return action to open group form
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'caf.group',
            'res_id': self.group_id.id,
            'view_mode': 'form',
            'target': 'current',
        }


class CAFAddMatchWizard(models.TransientModel):
    _name = 'caf.add.match.wizard'
    _description = 'Wizard to add a match to a group'

    group_id = fields.Many2one('caf.group', required=True)
    team_a_id = fields.Many2one('caf.team', required=True)
    team_b_id = fields.Many2one('caf.team', required=True)
    score_a = fields.Integer()
    score_b = fields.Integer()
    date = fields.Datetime()

    @api.onchange('group_id')
    def _onchange_group(self):
        """Limit team choices to teams that belong to the selected group."""
        if not self.group_id:
            return {'domain': {'team_a_id': [], 'team_b_id': []}}
        team_ids = self.group_id.membership_ids.mapped('team_id').ids
        return {'domain': {'team_a_id': [('id', 'in', team_ids)], 'team_b_id': [('id', 'in', team_ids)]}}

    @api.constrains('team_a_id', 'team_b_id')
    def _check_teams(self):
        for rec in self:
            if rec.team_a_id == rec.team_b_id:
                raise ValidationError('Team A and Team B must be different')

    def action_create_match(self):
        self.ensure_one()
        # ensure both teams belong to the group
        team_ids = self.group_id.membership_ids.mapped('team_id.id')
        if self.team_a_id.id not in team_ids or self.team_b_id.id not in team_ids:
            raise ValidationError('Both teams must belong to the selected group')
        match = self.env['caf.match'].create({
            'group_id': self.group_id.id,
            'date': self.date,
            'team_a_id': self.team_a_id.id,
            'team_b_id': self.team_b_id.id,
            'score_a': self.score_a,
            'score_b': self.score_b,
        })
        # recompute stats is automatic via depends, return to group form
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'caf.group',
            'res_id': self.group_id.id,
            'view_mode': 'form',
            'target': 'current',
        }


# moved constraints and compute method into CAFTournament class
