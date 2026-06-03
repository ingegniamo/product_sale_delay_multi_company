# Sale Delay Multi-Company

[![License: OPL-1](https://img.shields.io/badge/License-OPL_1-orange.svg?color=F1972B)](https://www.odoo.com/documentation/user/19.0/legal/licenses/licenses.html)
[![Odoo 19.0](https://img.shields.io/badge/Odoo-19.0-blue.svg?color=F1972B)](https://github.com/ingegniamo/product_sale_delay_multi_company)

Makes the Customer Lead Time (sale delay) field company-dependent on both product templates and product variants.

## Features

- Overrides the `sale_delay` field on `product.template` and `product.product` to be `company_dependent=True`
- Each company can set a different customer lead time for the same product, without affecting other companies
- Depends on `product_variant_sale_delay` for the per-variant sale delay foundation

## Usage

In a multi-company environment, open any product and set the **Customer Lead Time**. Each company sees and manages its own value independently. Switch between companies to configure company-specific lead times.

## Changelog

### 19.0.1.0.0

- Migration from Odoo 17 to Odoo 19.
- Align module to STeSI coding conventions (manifest, copyright headers, class naming).

### 17.0.0.3 (2026-05-27)

- Add functional README and Apps page description (`static/description/index.html`).
- Set English `summary` in `__manifest__.py`.

## Credits

**Authors**

* STeSI Consulting

**Contributors**

* Francesco Moccia — moccia.f@stesi.consulting
