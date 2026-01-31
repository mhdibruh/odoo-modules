Product Margin % (from Cost)
============================

This addon adds a computed **Margin %** field on:

- Product Template (``product.template``)
- Product Variant (``product.product``)

Formula
-------

Margin % = (Sale Price - Cost) / Cost * 100

- Template uses Sale Price = ``list_price``
- Variant uses Sale Price = ``lst_price`` (variant sale price)
- Cost = ``standard_price``

Security
--------

The field is visible only to users in the same group that can see cost:
``product.group_show_cost_price``.


