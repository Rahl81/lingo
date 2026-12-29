# -*- coding: utf-8 -*-

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import engines
from engines import check_placeholders
from engines.base import TranslationEngine, Response


def test_tutto_identico_nessun_problema():
    assert check_placeholders('Hello {0.SimFirstName}, <b>welcome</b>!',
                              'Ciao {0.SimFirstName}, <b>benvenuto</b>!') == []


def test_ordine_diverso_va_bene():
    assert check_placeholders('{0.SimFirstName} likes {1.SimName}',
                              '{1.SimName} piace a {0.SimFirstName}') == []


def test_segnaposto_mancante():
    p = check_placeholders('Hello {0.SimFirstName}', 'Ciao')
    assert p == ['manca {0.SimFirstName}']


def test_segnaposto_in_piu_o_modificato():
    p = check_placeholders('Hello {0.SimFirstName}', 'Ciao {0.SimFirstNome}')
    assert 'manca {0.SimFirstName}' in p
    assert '{0.SimFirstNome} in più o modificato' in p


def test_tag_di_genere_conservati():
    # le parole dentro i tag di genere si traducono: non sono un problema
    assert check_placeholders('{0.SimFirstName} is {M0.happy}{F0.glad}',
                              '{0.SimFirstName} è {M0.felice}{F0.contenta}') == []
    assert check_placeholders('{0.SimFirstName} is {M0.happy}{F0.glad}', 'è') == ['manca {0.SimFirstName}']


def test_tag_html_chiusura_persa():
    assert check_placeholders('<b>Hi</b>', '<b>Ciao') == ['manca </b>']


def test_entita_html():
    assert check_placeholders('Tom &amp; Jerry', 'Tom e Jerry') == ['manca &amp;']


def test_a_capo_letterale_e_reale():
    assert check_placeholders('one\\ntwo', 'uno\\ndue') == []
    assert check_placeholders('one\\ntwo', 'uno due') == ['numero di a capo diverso (originale 1, traduzione 0)']
    assert check_placeholders('one\ntwo', 'uno\ndue') == []


def test_resto_di_segnaposto_temporaneo():
    p = check_placeholders('Hello {0.SimFirstName}', 'Ciao {0.SimFirstName} (3)')
    assert p == ['resto di segnaposto temporaneo (3)']


def test_parentesi_gia_presenti_nell_originale_non_sono_un_problema():
    assert check_placeholders('Score (1) now', 'Punteggio (1) ora') == []


def test_ripetuto_due_volte():
    p = check_placeholders('{0.A} and {0.A}', '{0.A}')
    assert p == ['manca {0.A}']


class MotoreCheDimenticaIlSegnaposto(TranslationEngine):
    name = 'Smemorato'

    def translate(self, text):
        return Response(200, 'Ciao')  # perde (0)


class MotoreFedele(TranslationEngine):
    name = 'Fedele'

    def translate(self, text):
        return Response(200, text.replace('Hello', 'Ciao'))


def test_translate_segnala_segnaposto_perso(monkeypatch):
    monkeypatch.setitem(engines.ENGINES, 'smemorato', MotoreCheDimenticaIlSegnaposto())
    r = engines.translate('smemorato', 'Hello {0.SimFirstName}')
    assert r.status_code == 200 and r.warnings == ()
    assert r.text == 'Ciao {0.SimFirstName}'                 # rimesso al suo posto
    lunga = 'Hello {0.SimFirstName}' + ' and {1.SimName}' * 13   # troppi pezzi: si dice che cosa manca
    assert 'manca {0.SimFirstName}' in engines.translate('smemorato', lunga).warnings


def test_translate_motore_fedele_senza_avvisi(monkeypatch):
    monkeypatch.setitem(engines.ENGINES, 'fedele', MotoreFedele())
    r = engines.translate('fedele', 'Hello {0.SimFirstName}, <b>friend</b>\\nbye')
    assert r.text == 'Ciao {0.SimFirstName}, <b>friend</b>\\nbye'
    assert r.warnings == ()


def test_errori_del_motore_non_hanno_avvisi(monkeypatch):
    class Giu(TranslationEngine):
        name = 'Giu'

        def translate(self, text):
            return Response(429, 'bloccato')

    monkeypatch.setitem(engines.ENGINES, 'giu', Giu())
    assert engines.translate('giu', 'Hello {0.X}') == Response(429, 'bloccato')


# ---------- riparazione dei segnaposto modificati

import pytest
from engines.placeholders import repair_placeholders


@pytest.mark.parametrize('orig, tran, atteso', [
    ('{0.String} Settings', '{0.Impostazioni} Stringhe', '{0.String} Impostazioni Stringhe'),   # la parola persa si tiene
    ('Hi {0.SimFirstName}, I am {1.SimFirstName}', 'Ciao {0.Nome}, sono {1.Altro}',
     'Ciao {0.SimFirstName}, sono {1.SimFirstName}'),
    ('<b>Hello</b>', '<strong>Ciao</strong>', '<b>Ciao</b>'),
])
def test_riparazione_un_segnaposto_cambiato_per_uno(orig, tran, atteso):
    assert repair_placeholders(orig, tran) == atteso


@pytest.mark.parametrize('orig, tran', [
    ('Hello {0.Name}', 'Ciao'),                                  # perso: non si può inventare dove metterlo
    ('Hello', 'Ciao {0.Name}'),                                  # in più
    ('Hello {0.A} {0.B}', 'Ciao {0.X}'),                         # uno cambiato, uno perso
    ('Hello {0.Name}', 'Ciao {0.Name}'),                         # già a posto
])
def test_riparazione_non_tocca_i_casi_ambigui(orig, tran):
    assert repair_placeholders(orig, tran) == tran


def test_tag_di_genere_in_piu_non_sono_un_problema():
    assert engines.check_placeholders('{0.Name} is tired', '{0.Name} è stanc{M0.o}{F0.a}') == []
    # ... ma una riparazione non deve scambiarli per un segnaposto modificato
    assert repair_placeholders('{0.Name} is tired', '{0.Nome} è stanc{M0.o}{F0.a}') == '{0.Name} è stanc{M0.o}{F0.a}'
