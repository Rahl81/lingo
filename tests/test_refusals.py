# -*- coding: utf-8 -*-

import json
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

import engines
from engines import fallback
from engines.ai_base import AiEngine, Completion, looks_like_refusal
from engines.base import TranslationEngine, Response
from singletons.config import config
from storages.records import MainRecord
from utils.constants import FLAG_UNVALIDATED, FLAG_PROGRESS, FLAG_VALIDATED


class IaCensurata(AiEngine):
    """Rifiuta ogni gruppo che contiene la parola EXPLICIT; con SOFT risponde con un 'non posso'."""
    name = 'IaCensurata'
    available = True

    def __init__(self):
        self.gruppi = []

    def complete(self, system_prompt, user_message):
        ids = json.loads(user_message)
        self.gruppi.append(list(ids.values()))
        if any('EXPLICIT' in v for v in ids.values()):
            return Completion(200, '', 3, 0, 'refusal')
        risposta = {k: ('Mi dispiace, non posso tradurre questo.' if 'SOFT' in v else 'IA:' + v) for k, v in ids.items()}
        return Completion(200, json.dumps(risposta), 10, 10, 'stop')


class Riserva(TranslationEngine):
    name = 'Riserva'

    def __init__(self, codice=200):
        self.codice = codice
        self.visti = []

    def translate(self, text):
        self.visti.append(text)
        return Response(self.codice, 'RIS:' + text if self.codice == 200 else 'servizio giù')


@pytest.fixture
def riserva(monkeypatch):
    r = Riserva()
    monkeypatch.setitem(engines.ENGINES, 'riserva', r)
    vecchio = dict(config._ConfigManager__config['ai'])
    config.set_value('ai', 'fallback', 'Riserva')
    yield r
    config._ConfigManager__config['ai'] = vecchio


def test_rifiuto_isolato_le_altre_si_traducono():
    ia = IaCensurata()
    testi = [f'Frase {i}' for i in range(7)] + ['EXPLICIT frase'] + ['Altra']
    r = ia.translate_texts(testi)
    assert r.refused == {'EXPLICIT frase'} and r.failed == {'EXPLICIT frase': 'rifiutata dal servizio'}
    assert len(r.translations) == 8 and all(r.translations[t] == 'IA:' + t for t in testi if t != 'EXPLICIT frase')
    assert r.error is None and r.calls <= 1 + 2 * 4        # circa 2*log2(n) chiamate in più, non una per stringa
    assert ['EXPLICIT frase'] in ia.gruppi                  # la stringa colpevole è stata isolata


def test_piu_rifiuti():
    ia = IaCensurata()
    r = ia.translate_texts(['a', 'EXPLICIT 1', 'b', 'EXPLICIT 2', 'c'])
    assert r.refused == {'EXPLICIT 1', 'EXPLICIT 2'} and set(r.translations) == {'a', 'b', 'c'}


def test_rifiuto_a_parole_nella_risposta():
    ia = IaCensurata()
    r = ia.translate_texts(['ok', 'SOFT uno'])
    assert r.translations == {'ok': 'IA:ok'} and r.refused == {'SOFT uno'}


def test_looks_like_refusal():
    assert looks_like_refusal('Kiss me', "I'm sorry, but I can't help with that.")
    assert looks_like_refusal('Kiss me', 'Mi dispiace, non posso tradurlo')
    assert looks_like_refusal('Kiss me', 'Non posso farlo')
    assert not looks_like_refusal("Sorry, I can't", "Mi dispiace, non posso")   # l'originale diceva già così
    assert not looks_like_refusal('Kiss me', 'Baciami')
    assert not looks_like_refusal('Cannot', 'Non possiamo')


def test_riserva_traduce_i_rifiutati_da_rivedere(riserva):
    ia = IaCensurata()
    r = ia.translate_texts(['ok', 'EXPLICIT {0.SimFirstName}'])
    nota = fallback.translate_refused(r, 'IaCensurata')
    assert r.translations['EXPLICIT {0.SimFirstName}'] == 'RIS:EXPLICIT {0.SimFirstName}'
    assert r.warnings['EXPLICIT {0.SimFirstName}'] == ['rifiutata dalla IA, tradotta con Riserva']
    assert r.failed == {} and riserva.visti == ['EXPLICIT (0)']   # i motori classici vedono (0) al posto del segnaposto
    assert 'tradotte con Riserva' in nota
    assert 'ok' not in r.warnings


def test_nessuna_riserva_resta_non_tradotta():
    config.set_value('ai', 'fallback', '')
    r = IaCensurata().translate_texts(['EXPLICIT x'])
    nota = fallback.translate_refused(r, 'IaCensurata')
    assert 'EXPLICIT x' not in r.translations and 'nessun motore di riserva' in r.failed['EXPLICIT x']
    assert 'senza motore di riserva' in nota


def test_riserva_uguale_al_motore_principale(riserva):
    r = IaCensurata().translate_texts(['EXPLICIT x'])
    assert fallback.translate_refused(r, 'Riserva') is not None and 'EXPLICIT x' not in r.translations
    assert riserva.visti == []


def test_riserva_che_fallisce(monkeypatch, riserva):
    riserva.codice = 429
    r = IaCensurata().translate_texts(['EXPLICIT 1', 'EXPLICIT 2'])
    fallback.translate_refused(r, 'IaCensurata')
    assert len(riserva.visti) == 1                                   # al primo blocco si smette
    assert 'ha fallito' in r.failed['EXPLICIT 1'] and 'EXPLICIT 2' in r.failed and r.translations == {}


def test_niente_da_fare_senza_rifiuti(riserva):
    r = IaCensurata().translate_texts(['ok'])
    assert fallback.translate_refused(r, 'x') is None and riserva.visti == []


def test_worker_marca_da_rivedere_le_stringhe_della_riserva(riserva):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import windows.translate_dialog as td
    righe = [MainRecord(0, 1, 0, 0, s, '', FLAG_UNVALIDATED, None, None, None, None, None, [], '')
             for s in ('Normale', 'EXPLICIT scena')]
    w = td.AiBatchWorker(righe, IaCensurata())
    avvisi = []
    w.signals.warning.connect(avvisi.append)
    w.run()
    assert (righe[0].translate, righe[0].flag) == ('IA:Normale', FLAG_VALIDATED)
    assert (righe[1].translate, righe[1].flag) == ('RIS:EXPLICIT scena', FLAG_PROGRESS)
    assert any('rifiutata dalla IA' in a for a in avvisi) and any('tradotte con Riserva' in a for a in avvisi)
