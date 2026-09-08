# -*- coding: utf-8 -*-
# STeSI Consulting
# License OPL-1 (https://www.odoo.com/documentation/user/19.0/legal/licenses/licenses.html).
"""Porta i tempi di consegna per azienda dalla 17.0 alla 19.0.

Il `pre_init_hook` del modulo converte la colonna `sale_delay` a `jsonb`, e va
bene per un'installazione nuova. Su un database che arriva dalla 17.0 non basta,
per due ragioni:

1. Odoo chiama il `pre_init_hook` **solo in installazione**
   (`odoo/modules/loading.py`: `if update_operation == 'install'`). Su un
   database dove il modulo c'è già, all'aggiornamento non viene chiamato.

2. I valori che contano **non sono nella colonna**. Nella 17.0 un campo
   `company_dependent` è memorizzato in `ir_property`; la colonna scalare
   rimasta da prima non veniva nemmeno letta. Portarsela dietro non
   conserverebbe la logica: la cambierebbe.

Quindi qui si ricostruisce il `jsonb` **dalle proprietà**, una chiave per
azienda, ed è quello che la 19.0 legge. La colonna scalare viene ignorata, come
la ignorava la 17.0.

`ir.property` nella 19.0 non esiste più — né il modello né la tabella — e
l'aggiornamento del nucleo la elimina. Se è già sparita quando questo script
gira, si legge la copia lasciata in `stesi_sale_delay_backup` da chi è passato
prima, sul lato 17.0:

  * automaticamente, da `migrations/17.0.0.3/post-migration.py` sul ramo 17.0
    di questo stesso modulo, che gira al primo aggiornamento del modulo sul 17;
  * a mano, da `plans/terzani_sale_delay.py <database>`, che fa la stessa cosa
    e sa anche **controllare** il risultato da questa parte del guado.

Se non c'è nemmeno quella non si inventa niente: si converte la colonna e si
scrive un errore nel log, così chi aggiorna sa che i valori vanno recuperati da
un backup. E in coda si verifica di aver rimesso tutto, confrontando i valori
attesi con quelli che stanno davvero nel jsonb.
"""
import json
import logging

_logger = logging.getLogger(__name__)

TABELLE = {
    'product.template': 'product_template',
    'product.product': 'product_product',
}
COPIA = 'stesi_sale_delay_backup'


def _esiste(cr, tabella):
    cr.execute("SELECT 1 FROM information_schema.tables WHERE table_name = %s", (tabella,))
    return bool(cr.fetchone())


def _tipo_colonna(cr, tabella):
    cr.execute("""
        SELECT data_type FROM information_schema.columns
         WHERE table_name = %s AND column_name = 'sale_delay'
    """, (tabella,))
    riga = cr.fetchone()
    return riga[0] if riga else None


def _sorgente(cr):
    """Da dove si leggono i valori per azienda: la copia, o `ir_property`."""
    if _esiste(cr, COPIA):
        return COPIA, """
            SELECT modello, res_id, company_id, valore FROM {tabella}
        """.format(tabella=COPIA)
    if _esiste(cr, 'ir_property'):
        return 'ir_property', """
            SELECT f.model AS modello,
                   split_part(p.res_id, ',', 2)::integer AS res_id,
                   p.company_id,
                   p.value_integer AS valore
              FROM ir_property p
              JOIN ir_model_fields f ON f.id = p.fields_id
             WHERE f.name = 'sale_delay'
               AND f.model IN ('product.template', 'product.product')
               AND p.res_id IS NOT NULL
               AND p.company_id IS NOT NULL
               AND p.value_integer IS NOT NULL
               AND p.value_integer <> 0
        """
    return None, None


def _avvisa_sui_default_per_azienda(cr, nome_sorgente):
    """Le proprietà con `res_id` nullo sono il default per azienda.

    Nella 19.0 l'equivalente è un record di `ir.default`, che è un'altra cosa da
    un valore per prodotto. Sul database del cliente non ce n'è nessuna (contate:
    zero), quindi qui non si converte niente a mano: si segnala, perché è meglio
    un log esplicito che una conversione scritta a occhi chiusi.
    """
    if nome_sorgente != 'ir_property':
        return
    cr.execute("""
        SELECT count(*) FROM ir_property p
          JOIN ir_model_fields f ON f.id = p.fields_id
         WHERE f.name = 'sale_delay' AND p.res_id IS NULL
    """)
    quante = cr.fetchone()[0]
    if quante:
        _logger.error(
            "sale_delay: %s proprieta' sono default per azienda (res_id nullo) e "
            "NON sono state convertite: nella 19.0 servirebbe un ir.default. "
            "Vanno riportate a mano.", quante)


def migrate(cr, version):
    if not version:
        return  # installazione: se ne occupa il pre_init_hook

    nome_sorgente, query = _sorgente(cr)
    if not query:
        _logger.error(
            "sale_delay: ne' %s ne' ir_property sono presenti. I tempi di consegna "
            "per azienda della 17.0 NON possono essere recuperati da questo script: "
            "vanno ripresi da un backup precedente all'aggiornamento.", COPIA)
    else:
        cr.execute(query)
        valori = {}   # {(tabella, id_record): {id_azienda: giorni}}
        for modello, res_id, company_id, valore in cr.fetchall():
            tabella = TABELLE.get(modello)
            if not tabella or not res_id or not company_id or not valore:
                continue
            valori.setdefault((tabella, res_id), {})[str(company_id)] = valore
        _logger.info("sale_delay: %s valori per azienda letti da %s, su %s record",
                     sum(len(v) for v in valori.values()), nome_sorgente, len(valori))
        _avvisa_sui_default_per_azienda(cr, nome_sorgente)

    # 1. la colonna diventa jsonb, buttando lo scalare: nella 17.0 non era letto
    for tabella in TABELLE.values():
        tipo = _tipo_colonna(cr, tabella)
        if tipo is None or tipo == 'jsonb':
            continue
        cr.execute("""
            ALTER TABLE {tabella}
            ALTER COLUMN sale_delay TYPE jsonb USING NULL
        """.format(tabella=tabella))
        _logger.info("sale_delay: %s.sale_delay convertita da %s a jsonb", tabella, tipo)

    if not query:
        return

    # 2. si riempie con i valori delle proprieta'
    scritti = 0
    for (tabella, res_id), per_azienda in valori.items():
        cr.execute("""
            UPDATE {tabella} SET sale_delay = %s::jsonb WHERE id = %s
        """.format(tabella=tabella), (json.dumps(per_azienda), res_id))
        scritti += cr.rowcount
    _logger.info("sale_delay: %s record valorizzati", scritti)

    # 3. si controlla di aver rimesso tutto: i valori attesi contro quelli che
    #    stanno davvero nel jsonb. Un aggiornamento che perde dati per strada
    #    non deve passare in silenzio.
    _verifica(cr, valori, scritti)


def _verifica(cr, valori, scritti):
    attesi = sum(len(v) for v in valori.values())
    trovati = 0
    for tabella in TABELLE.values():
        cr.execute("""
            SELECT coalesce(sum(jsonb_array_length(
                       coalesce(jsonb_path_query_array(sale_delay, '$.keyvalue()'), '[]'::jsonb))), 0)
              FROM {tabella} WHERE sale_delay IS NOT NULL
        """.format(tabella=tabella))
        trovati += int(cr.fetchone()[0] or 0)

    if scritti != len(valori):
        _logger.error(
            "sale_delay: %s record da valorizzare ma %s aggiornati: %s non "
            "esistono piu' a database (prodotti cancellati fra la copia e "
            "l'aggiornamento?)", len(valori), scritti, len(valori) - scritti)
    if trovati < attesi:
        _logger.error(
            "sale_delay: attesi %s valori per azienda, nel jsonb ce ne sono %s. "
            "CONTROLLARE: qualcosa non e' stato riportato.", attesi, trovati)
    else:
        _logger.info(
            "sale_delay: verifica a posto, %s valori per azienda su %s record",
            trovati, scritti)
