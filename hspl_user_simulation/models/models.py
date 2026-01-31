# Copyright 2018, 2024 Heliconia Solutions Pvt Ltd (https://heliconia.io)

import logging

import pytz

from odoo import SUPERUSER_ID, api, models
from odoo.exceptions import AccessDenied
from odoo.http import request

_logger = logging.getLogger(__name__)


class ResUsers(models.Model):
    _inherit = "res.users"

    @classmethod
    def _login(cls, db, login, password, user_agent_env):
        if not password:
            raise AccessDenied()
        
        # Safe access to request objects - check if we're in HTTP context (not XML-RPC)
        try:
            if request and hasattr(request, 'httprequest') and hasattr(request.httprequest, 'environ'):
                ip = request.httprequest.environ.get("REMOTE_ADDR", "n/a")
            else:
                # XML-RPC context - use user_agent_env or default
                ip = user_agent_env.get("remote_addr", "n/a")
        except (AttributeError, RuntimeError, TypeError):
            ip = "n/a"
        
        try:
            with cls.pool.cursor() as cr:
                self = api.Environment(cr, SUPERUSER_ID, {})[cls._name]
                with self._assert_can_auth():
                    user = self.search(
                        self._get_login_domain(login),
                        order=self._get_login_order(),
                        limit=1,
                    )
                    if not user:
                        raise AccessDenied()
                    user = user.with_user(user)
                    
                    # Safe check for request.params - only in HTTP context
                    # In XML-RPC, request.params doesn't exist, so skip user simulation check
                    try:
                        if (request and hasattr(request, 'params') and 
                            type(request.params).__name__ == "dict" and 
                            hasattr(request, 'session') and
                            not request.session.get("user_simulation_login")):
                            user._check_credentials(password, user_agent_env)
                        elif not request or not hasattr(request, 'params'):
                            # XML-RPC context - always check credentials
                            user._check_credentials(password, user_agent_env)
                    except (AttributeError, RuntimeError, TypeError):
                        # XML-RPC context - always check credentials
                        user._check_credentials(password, user_agent_env)
                    
                    # Safe access to cookies - only in HTTP context
                    try:
                        if request and hasattr(request, 'httprequest') and hasattr(request.httprequest, 'cookies'):
                            tz = request.httprequest.cookies.get("tz")
                        else:
                            tz = None
                    except (AttributeError, RuntimeError, TypeError):
                        tz = None
                    
                    if tz in pytz.all_timezones and (
                        not user.tz or not user.login_date
                    ):
                        # first login or missing tz -> set tz to browser tz
                        user.tz = tz
                    user._update_last_login()
        except AccessDenied:
            _logger.info("Login failed for db:%s login:%s from %s", db, login, ip)
            raise
        _logger.info("Login successful for db:%s login:%s from %s", db, login, ip)
        return user.id

    @api.model
    def check_for_user_simulation(self, user_id):
        # got the call here : we will check here the group and if it is simulated or not
        if (
            user_id
            in self.env.ref("hspl_user_simulation.group_user_simulation").users.ids
        ):
            return True
        
        # Safe access to request.session - only in HTTP context
        try:
            if (request and hasattr(request, 'session') and
                self.env.ref("hspl_user_simulation.group_user_simulation").users.ids
                and user_id
                not in self.env.ref("hspl_user_simulation.group_user_simulation").users.ids
                and request.session.get("is_simulated")):
                return True
            if request and hasattr(request, 'session'):
                request.session["is_simulated"] = False
        except (AttributeError, RuntimeError, TypeError):
            # XML-RPC context - no session available
            pass
        
        return False

    @api.model
    def name_search(self, name="", args=None, operator="ilike", limit=100):
        if self.env.context.get("user_simulation_context"):
            user_ids = self.env.ref("base.group_user").users.ids
            args = args or []
            args += [("id", "in", user_ids)]
        return super().name_search(name=name, args=args, operator=operator, limit=limit)
