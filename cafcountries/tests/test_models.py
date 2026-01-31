from odoo.tests.common import TransactionCase


class TestMyModuleModels(TransactionCase):
    def setUp(self):
        super(TestMyModuleModels, self).setUp()
        self.MyModel = self.env['my.module.model']
        self.Line = self.env['my.module.line']
        self.Country = self.env['res.country']

    def test_create_model_with_lines_and_total(self):
        # Create a parent model
        parent = self.MyModel.create({
            'name': 'Test Parent',
            'amount': 10.0,
        })

        # Create lines linked to parent
        line1 = self.Line.create({
            'model_id': parent.id,
            'quantity': 2.0,
            'price': 5.0,
        })
        line2 = self.Line.create({
            'model_id': parent.id,
            'quantity': 3.0,
            'price': 2.0,
        })

        parent.refresh()
        # total should equal sum of line subtotals (2*5 + 3*2 = 10 + 6 = 16)
        self.assertEqual(parent.total, 16.0)

    def test_city_model_country_link(self):
        City = self.env['res.country.city']
        # Create a temporary country
        country = self.Country.create({'name': 'Testland', 'code': 'TL'})
        city = City.create({
            'name': 'Test City',
            'country_id': country.id,
        })
        self.assertEqual(city.country_code, 'TL')
        self.assertEqual(city.country_name, 'Testland')
