# -*- coding: utf-8 -*-
# STeSI Consulting - Francesco Moccia
# License OPL-1 (https://www.odoo.com/documentation/user/19.0/legal/licenses/licenses.html).
from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    sale_delay = fields.Integer(company_dependent=True)


class ProductProduct(models.Model):
    _inherit = 'product.product'

    sale_delay = fields.Integer(company_dependent=True)
