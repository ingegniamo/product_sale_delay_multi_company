# -*- coding: utf-8 -*-
# STeSI Consulting
# License OPL-1.
"""Mette al sicuro i tempi di consegna per azienda, in vista della 19.0.

Questo campo è `company_dependent`: nella 17.0 i suoi valori stanno in
`ir_property`, **non** nella colonna `sale_delay`, che è rimasta da prima e non
viene nemmeno letta.

Nella 19.0 `ir.property` non esiste più — né il modello né la tabella — e i
valori vivono in una colonna `jsonb` con l'id dell'azienda come chiave. La
conversione la fa il modulo, in
`migrations/19.0.1.0.2/pre-migration.py` sul ramo 19.0, ma quello script gira
**durante** l'aggiornamento, quando `ir_property` può essere già stata
eliminata: l'aggiornamento del nucleo viene prima del nostro modulo.

Per questo la copia si fa **adesso**, mentre il database è ancora alla 17.0 e le
proprietà ci sono. La tabella `stesi_sale_delay_backup` non appartiene a nessun
modulo Odoo, quindi l'aggiornamento non la tocca, e lo script della 19 la
rilegge.

Lo script è idempotente: rifà la copia ogni volta che gira, così se il modulo
viene aggiornato più volte prima dell'aggiornamento di versione la copia è
sempre quella dell'ultimo momento utile.
"""
import logging

_logger = logging.getLogger(__name__)

COPIA = 'stesi_sale_delay_backup'


def _esiste(cr, tabella):
    cr.execute("SELECT 1 FROM information_schema.tables WHERE table_name = %s", (tabella,))
    return bool(cr.fetchone())


def migrate(cr, version):
    if not version:
        return  # installazione nuova: non c'è niente da salvare

    if not _esiste(cr, 'ir_property'):
        _logger.info("sale_delay: ir_property non c'è, niente da copiare")
        return

    cr.execute("""
        SELECT count(*)
          FROM ir_property p
          JOIN ir_model_fields f ON f.id = p.fields_id
         WHERE f.name = 'sale_delay'
           AND f.model IN ('product.template', 'product.product')
    """)
    quante = cr.fetchone()[0]
    if not quante:
        _logger.info("sale_delay: nessuna proprietà da copiare")
        return

    cr.execute("DROP TABLE IF EXISTS %s" % COPIA)
    cr.execute("""
        CREATE TABLE {copia} AS
        SELECT f.model                               AS modello,
               split_part(p.res_id, ',', 2)::integer AS res_id,
               p.company_id                          AS company_id,
               p.value_integer                       AS valore
          FROM ir_property p
          JOIN ir_model_fields f ON f.id = p.fields_id
         WHERE f.name = 'sale_delay'
           AND f.model IN ('product.template', 'product.product')
           AND p.res_id IS NOT NULL
           AND p.company_id IS NOT NULL
           AND p.value_integer IS NOT NULL
           AND p.value_integer <> 0
    """.format(copia=COPIA))
    cr.execute("CREATE INDEX %s_idx ON %s (modello, res_id, company_id)" % (COPIA, COPIA))

    cr.execute("SELECT count(*) FROM %s" % COPIA)
    copiate = cr.fetchone()[0]
    _logger.info(
        "sale_delay: copiate %s proprietà su %s in %s, per l'aggiornamento alla 19.0",
        copiate, quante, COPIA)

    # Le proprietà con `res_id` nullo sono il default per azienda: nella 19.0
    # l'equivalente è un record di `ir.default`, che è un'altra cosa da un
    # valore per prodotto. Non si convertono a occhi chiusi: si segnalano.
    cr.execute("""
        SELECT count(*) FROM ir_property p
          JOIN ir_model_fields f ON f.id = p.fields_id
         WHERE f.name = 'sale_delay' AND p.res_id IS NULL
    """)
    default = cr.fetchone()[0]
    if default:
        _logger.error(
            "sale_delay: %s proprietà sono default per azienda (res_id nullo) e "
            "NON sono nella copia: nella 19.0 servirebbe un ir.default. "
            "Vanno riportate a mano.", default)
