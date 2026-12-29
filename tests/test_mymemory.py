# -*- coding: utf-8 -*-

import json

import pytest

from engines import mymemory


class Risposta:
    def __init__(self, contenuto, codice=200):
        self.status_code = codice
        self._c = contenuto

    def json(self):
        return self._c


def traduci(monkeypatch, contenuto, testo='Hello'):
    monkeypatch.setattr(mymemory, 'get_with_retry', lambda *a, **k: (Risposta(contenuto), None))
    return mymemory.MyMemoryEngine().translate(testo)


def test_traduzione_normale(monkeypatch):
    r = traduci(monkeypatch, {'responseData': {'translatedText': 'Ciao'}, 'quotaFinished': False, 'responseStatus': 200})
    assert (r.status_code, r.text) == (200, 'Ciao')


@pytest.mark.parametrize('contenuto', [
    {'responseData': {'translatedText': 'MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS FOR TODAY.'}},
    {'responseData': {'translatedText': 'qualsiasi'}, 'quotaFinished': True},
    {'responseData': {'translatedText': 'qualsiasi'}, 'responseStatus': 429}])
def test_limite_giornaliero_non_diventa_una_traduzione(monkeypatch, contenuto):
    r = traduci(monkeypatch, contenuto)
    assert r.status_code == 429 and 'finito le traduzioni gratuite' in r.text and 'WARNING' not in r.text


def test_lingue_uguali(monkeypatch):
    r = traduci(monkeypatch, {'responseData': {'translatedText': 'PLEASE SELECT TWO DISTINCT LANGUAGES'}})
    assert r.status_code == 400


def test_risposta_illeggibile(monkeypatch):
    assert traduci(monkeypatch, {'altro': 1}).status_code == 500


# --- risposte vere del servizio: la prima è la frase più simile dell'archivio, non per forza la nostra

def archivio(prima, *voci):
    return {'responseData': {'translatedText': prima},
            'matches': [{'segment': s, 'translation': t, 'created-by': chi} for s, t, chi in voci]}


@pytest.mark.parametrize('testo, contenuto, giusto', [
    ('What was that just now?', archivio(
        '(Che cosa &lt;i&gt;era&lt;/i&gt; quello ...?)',
        ('What <i>was</i> that just now?', '(Che cosa &lt;i&gt;era&lt;/i&gt; quello ...?)', 'MateCat'),
        ('What was that just now?', "Cos'è stato adesso?", 'MT!'), ('Who was that just now?', 'Chi è stato poco fa?', 'MateCat')),
     "Cos'è stato adesso?"),
    ('What are you doing here?', archivio(
        'Che ci fai qui?”&#10;', ('What are you doing here?', 'Che ci fai qui?”&#10;', 'MateCat'),
        ('What are you doing here?', 'Che ci fai qui?', 'MateCat')), 'Che ci fai qui?'),
    ('Go Here', archivio('Andate QUI. Grazie Trish!', ('Go HERE.', 'Andate QUI. Grazie Trish!', 'Public_Corpora'),
                         ('Go here。', 'Andare qui.', 'Public_Corpora')), 'Andare qui'),
    ('Level 25 (0)', archivio('Livello 25', ('Level 25', 'Livello 25', 'MateCat'), ('Level 25 (0)', 'Livello 25 (0)', 'MT!')),
     'Livello 25 (0)'),
    ('Call for Service', archivio("Contattare l'assistenza.", ('Call for service!', 'Call for service!', 'MateCat'),
                                  ('Call for service.', "Contattare l'assistenza.", 'MateCat')), "Contattare l'assistenza"),
    ('Something new', archivio('Qualcosa', ('Something', 'Qualcosa', 'MateCat')), 'Qualcosa'),       # non c'è di meglio
])
def test_si_sceglie_la_frase_vera_non_quella_simile(monkeypatch, testo, contenuto, giusto):
    assert traduci(monkeypatch, contenuto, testo).text == giusto


def test_codici_inventati_tolti_con_ogni_motore():
    from engines import memory
    from engines.placeholders import remove_invented_codes
    from engines.rules import check_text, fix_text
    brutta = '(Che cosa &lt;i&gt;era&lt;/i&gt; quello ...?)'
    assert fix_text('What was that just now?', brutta) == 'Che cosa era quello ...?'
    assert check_text('What was that just now?', 'Che cosa era quello ...?') == []
    assert memory.lookup(['Hi you'], search=lambda t: ['Ciao &lt;b&gt;tu&lt;/b&gt;'], ready=lambda: True).hits == {'Hi you': 'Ciao tu'}
    for originale, tradotto in (                                # se l'originale li ha, non si tocca niente
            ('<i>Hi</i> you', '<i>Ciao</i> a te'), ('Bed &amp; Bath', 'Letto &amp; Bagno'), ('I <3 you', 'Ti <3'),
            ('(maybe) yes', '(forse sì)'), ('"Hi"', '"Ciao"'), ('Hi {0.SimFirstName}', 'Ciao {0.SimFirstName}')):
        assert remove_invented_codes(originale, tradotto) == tradotto
        assert fix_text(originale, tradotto) == tradotto
