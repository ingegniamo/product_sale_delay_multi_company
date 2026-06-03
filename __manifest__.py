# -*- coding: utf-8 -*-
# STeSI Consulting - Francesco Moccia
# License OPL-1 (https://www.odoo.com/documentation/user/19.0/legal/licenses/licenses.html).
{
    'name': "Sale Delay Multi-Company",
    'summary': "Company-dependent customer lead time on products and variants",
    'license': 'OPL-1',
    'author': "STeSI Consulting",
    'category': 'Inventory',
    'version': '19.0.1.0.0',
    'website': "https://github.com/ingegniamo/product_sale_delay_multi_company",

    'depends': [
        'product',
        'product_variant_sale_delay',
    ],

    'pre_init_hook': 'pre_init_hook',
}
