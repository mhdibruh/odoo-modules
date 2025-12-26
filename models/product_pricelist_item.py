# -*- coding: utf-8 -*-
from odoo import fields, models

class ProductPricelistItem(models.Model):
    _inherit = "product.pricelist.item"

    sh_brand_id = fields.Many2one(
        "sh.product.brand",
        string="Brand",
        help="Apply this price rule only to products of this brand.",
    )

    applied_on = fields.Selection(
        selection_add=[("brand", "Product Brand")],
        ondelete={"brand": "set default"},
    )

    # EXACT field names that already exist in database
    margin_percentage_from = fields.Float(
        string="Margin % From",
        digits='Product Price',
    )
    
    margin_percentage_to = fields.Float(
        string="Margin % To",
        digits='Product Price',
    )

    def _get_pv_base_price(self, product, uom=None):
        """Get PV (Prix de Vente) base price - product list price.
        
        Respects UoM if provided, otherwise uses product's default UoM.
        """
        price = product.list_price or 0.0
        if uom and product.uom_id and uom != product.uom_id:
            price = product.uom_id._compute_price(price, uom)
        return price

    def _compute_margin_pct_from_pv(self, product, pv_price):
        """Calculate margin percentage from PV (Prix de Vente).
        
        Formula: (PV - Cost) / PV * 100
        This gives margin as a percentage of the selling price.
        
        :param product: product record
        :param pv_price: PV (list price) value
        :return: margin percentage (0.0 if PV is 0)
        """
        cost = product.standard_price or 0.0
        if not pv_price:
            return 0.0
        return (pv_price - cost) / pv_price * 100.0

    def _is_margin_in_band(self, margin_pct):
        """Check if margin percentage is within the specified band.
        
        :param margin_pct: current margin percentage
        :return: True if within range, False otherwise
        """
        self.ensure_one()
        if self.margin_percentage_from and margin_pct < self.margin_percentage_from:
            return False
        if self.margin_percentage_to and margin_pct > self.margin_percentage_to:
            return False
        return True

    def _is_applicable_for(self, product, qty_in_product_uom):
        """Override to add brand and margin percentage checks.
        
        Brand check:
        - If applied_on='brand' and sh_brand_id is set, only apply to products with that brand
        
        Margin check:
        - If margin_percentage_from and margin_percentage_to are set,
          only apply this rule if the product's current margin percentage
          (calculated from PV/list_price and cost/standard_price) is within the range.
        
        This works with the existing 'formula' compute_price option.
        """
        # First, call the parent method to check standard conditions
        res = super()._is_applicable_for(product, qty_in_product_uom)
        
        # If standard conditions already failed, no need to check brand/margin
        if not res:
            return res
        
        # Check brand: if applied_on='brand' and sh_brand_id is set, only apply to products with that brand
        if self.applied_on == 'brand' and self.sh_brand_id:
            product_brand = product.sh_brand_id if hasattr(product, 'sh_brand_id') else False
            if not product_brand or product_brand.id != self.sh_brand_id.id:
                return False
        
        # Check margin percentage only if margin band fields are set
        # This works for 'formula' compute_price option
        if self.margin_percentage_from or self.margin_percentage_to:
            # Get PV (Prix de Vente) - product list price
            pv = self._get_pv_base_price(product, uom=None)
            
            # If PV is 0, can't calculate margin, skip this rule
            if not pv:
                return False
            
            # Calculate margin percentage: (PV - Cost) / PV * 100
            margin_pct = self._compute_margin_pct_from_pv(product, pv)
            
            # Check if margin is within the specified band
            if not self._is_margin_in_band(margin_pct):
                return False
        
        return res