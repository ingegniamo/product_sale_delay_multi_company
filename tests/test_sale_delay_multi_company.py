# -*- coding: utf-8 -*-
# STeSI Consulting
# License OPL-1.
"""Test di product_sale_delay_multi_company.

Il modulo rende `sale_delay` dipendente dall'azienda, sul modello e sulla
variante. E' un campo del nucleo Odoo che il modulo ridichiara: se la
dichiarazione si perdesse, il valore tornerebbe unico per tutte le aziende
senza che niente si rompa, e sul cliente sono 416 righe di dati.

Nella 17.0 i valori stavano in `ir.property`; sulla 19 quel modello non esiste
piu' e vivono in una colonna jsonb per azienda. Da qui la migrazione
`19.0.1.0.2/pre-migration.py`.
"""

from odoo import fields as odoo_fields
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestSaleDelayPerAzienda(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.azienda = cls.env.company
        cls.seconda = cls.env['res.company'].create({'name': 'Azienda Riordino'})
        cls.modello = cls.env['product.template'].create({'name': 'Articolo con riordino'})
        cls.variante = cls.modello.product_variant_ids[:1]

    # ------------------------------------------------ la dichiarazione
    def test_sale_delay_e_dipendente_dall_azienda(self):
        """E' il cuore del modulo, e la ragione della migrazione dei dati."""
        for modello in ('product.template', 'product.product'):
            campo = self.env[modello]._fields['sale_delay']
            self.assertTrue(
                campo.company_dependent,
                f"{modello}.sale_delay deve restare dipendente dall'azienda")

    def test_e_intero_come_nella_19(self):
        """La 17.0 lo aveva Float, la 19.0 Integer: se qui tornasse Float, la
        colonna jsonb conterrebbe decimali e la conversione si romperebbe."""
        self.assertIsInstance(
            self.env['product.template']._fields['sale_delay'], odoo_fields.Integer)
        self.assertIsInstance(
            self.env['product.product']._fields['sale_delay'], odoo_fields.Integer)

    # ------------------------------------------------ il valore per azienda
    def test_ogni_azienda_ha_il_suo_valore_sul_modello(self):
        self.modello.with_company(self.azienda).sale_delay = 7
        self.modello.with_company(self.seconda).sale_delay = 21

        self.assertEqual(self.modello.with_company(self.azienda).sale_delay, 7)
        self.assertEqual(self.modello.with_company(self.seconda).sale_delay, 21,
                         "la seconda azienda non vede il valore della prima")

    def test_ogni_azienda_ha_il_suo_valore_sulla_variante(self):
        self.variante.with_company(self.azienda).sale_delay = 3
        self.variante.with_company(self.seconda).sale_delay = 30

        self.assertEqual(self.variante.with_company(self.azienda).sale_delay, 3)
        self.assertEqual(self.variante.with_company(self.seconda).sale_delay, 30)

    def test_azienda_senza_valore_legge_zero(self):
        self.modello.with_company(self.azienda).sale_delay = 12
        terza = self.env['res.company'].create({'name': 'Azienda Senza Riordino'})
        self.assertEqual(
            self.modello.with_company(terza).sale_delay, 0,
            "un'azienda senza valore proprio non eredita quello di un'altra")

    def test_il_valore_sopravvive_a_una_rilettura(self):
        """Scritto e riletto da un altro recordset: verifica che finisca
        davvero nella colonna e non solo nella cache."""
        self.modello.with_company(self.seconda).sale_delay = 45
        self.env.invalidate_all()
        riletto = self.env['product.template'].browse(self.modello.id)
        self.assertEqual(riletto.with_company(self.seconda).sale_delay, 45)

    def test_modello_e_variante_sono_indipendenti(self):
        """`product_variant_sale_delay` permette il valore per variante: qui si
        fissa che la variante non venga sovrascritta da quello del modello."""
        self.modello.with_company(self.azienda).sale_delay = 10
        self.variante.with_company(self.azienda).sale_delay = 2
        self.assertEqual(self.modello.with_company(self.azienda).sale_delay, 10)
        self.assertEqual(self.variante.with_company(self.azienda).sale_delay, 2)

    # ------------------------------------------------ la colonna
    def test_il_dato_sta_in_una_colonna_jsonb_per_azienda(self):
        """La forma sul database e' quella che la migrazione deve produrre."""
        self.modello.with_company(self.azienda).sale_delay = 9
        self.modello.flush_recordset()
        self.env.cr.execute("""
            SELECT data_type FROM information_schema.columns
             WHERE table_name = 'product_template' AND column_name = 'sale_delay'
        """)
        tipo = self.env.cr.fetchone()
        self.assertEqual(tipo and tipo[0], 'jsonb',
                         "sulla 19 il campo per azienda vive in una colonna jsonb")

        self.env.cr.execute(
            "SELECT sale_delay FROM product_template WHERE id = %s", (self.modello.id,))
        contenuto = self.env.cr.fetchone()[0]
        self.assertEqual(contenuto.get(str(self.azienda.id)), 9,
                         "il valore e' indicizzato per id azienda")
