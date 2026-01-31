from odoo import http
from odoo.http import request

class CafCountriesController(http.Controller):
    
    @http.route('/cafcountries/page', type='http', auth='user', website=True)
    def caf_page(self, **kwargs):
        records = request.env['my.module.model'].search([])
        # Render template from this module
        return request.render('cafcountries.template_page', {
            'records': records,
        })
    
    @http.route('/cafcountries/api/data', type='json', auth='user')
    def get_data(self):
        records = request.env['my.module.model'].search_read([], ['name', 'amount'])
        return {'data': records}