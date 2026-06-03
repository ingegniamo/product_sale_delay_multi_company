# -*- coding: utf-8 -*-
# STeSI Consulting - Francesco Moccia
# License OPL-1 (https://www.odoo.com/documentation/user/19.0/legal/licenses/licenses.html).
from . import models


def pre_init_hook(env):
    """Convert the existing Integer `sale_delay` columns to JSONB before Odoo
    redefines the field as `company_dependent=True`.

    In Odoo 19 a `company_dependent` field is stored as a JSONB column keyed
    by company id. The plain `ALTER COLUMN ... TYPE jsonb USING <int>::jsonb`
    that Odoo emits when promoting an Integer to a company-dependent field
    fails because PostgreSQL cannot directly cast `integer` to `jsonb`.

    This hook performs the conversion explicitly:
      * non-NULL / non-zero values become `{"<default_company_id>": value}`
      * NULL or zero values become NULL (no per-company entry)
    """
    cr = env.cr
    cr.execute("SELECT id FROM res_company ORDER BY id LIMIT 1")
    row = cr.fetchone()
    if not row:
        return
    default_company_id = int(row[0])

    for table in ('product_template', 'product_product'):
        cr.execute(
            """
            SELECT data_type FROM information_schema.columns
            WHERE table_name = %s AND column_name = 'sale_delay'
            """,
            (table,),
        )
        col = cr.fetchone()
        if not col or col[0] == 'jsonb':
            continue
        cr.execute(
            f"""
            ALTER TABLE {table}
            ALTER COLUMN sale_delay TYPE jsonb
            USING CASE
                WHEN sale_delay IS NULL OR sale_delay = 0 THEN NULL
                ELSE jsonb_build_object(%s::text, sale_delay)
            END
            """,
            (default_company_id,),
        )
