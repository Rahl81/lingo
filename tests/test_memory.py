# -*- coding: utf-8 -*-

import json

import pytest

from engines import memory
from engines.ai_base import AiEngine, Completion
from singletons.state import app_state


class Finto(AiEngine):
    name = 'FintoMem'

    def __init__(self):
        self.chiamate = []

    def complete(self, system_prompt, user_message):
        inviati = json.loads(user_message)
        self.chiamate.append(inviati)
        return Completion(200, json.dumps({k: 'IA:' + v for k, v in inviati.items()}), 10, 20, 'stop')

    def inviati(self):
        return [t for c in self.chiamate for t in c.values()]


def dizionario(dati):
    return lambda testo: dati.get(testo, [])


PRONTO = lambda: True


def test_tutto_in_memoria_nessuna_chiamata():
    m = Finto()
    r = memory.translate_batch(m, ['Hello', 'World'], search=dizionario({'Hello': ['Ciao'], 'World': ['Mondo']}),
                               ready=PRONTO)
    assert r.translations == {'Hello': 'Ciao', 'World': 'Mondo'}
    assert m.chiamate == [] and r.calls == 0 and (r.input_tokens, r.output_tokens) == (0, 0)
    assert r.from_memory == {'Hello', 'World'}
    assert r.memory_summary == "Memoria di traduzione: 2 trovate, 0 da tradurre con il motore."


def test_solo_il_testo_nuovo_va_all_api():
    m = Finto()
    r = memory.translate_batch(m, ['Hello', 'Brand new', 'World'], search=dizionario({'Hello': ['Ciao']}), ready=PRONTO)
    assert m.inviati() == ['Brand new', 'World']          # 'Hello' non viene inviato
    assert r.translations == {'Hello': 'Ciao', 'Brand new': 'IA:Brand new', 'World': 'IA:World'}
    assert r.from_memory == {'Hello'} and r.failed == {}
    assert "1 trovate, 2 da tradurre con il motore" in r.memory_summary


def test_piu_traduzioni_note_prima_valida_e_segnalata():
    m = Finto()
    r = memory.translate_batch(m, ['Hello'], search=dizionario({'Hello': ['Ciao', 'Salve', 'Ciao']}), ready=PRONTO)
    assert r.translations == {'Hello': 'Ciao'} and r.ambiguous == {'Hello'}
    assert '1 hanno più traduzioni' in r.memory_summary
    # la stessa traduzione ripetuta in più dizionari non è ambigua
    r = memory.translate_batch(m, ['Hello'], search=dizionario({'Hello': ['Ciao', 'Ciao']}), ready=PRONTO)
    assert r.ambiguous == set()


def test_traduzione_con_segnaposto_diversi_non_si_usa():
    m = Finto()
    dati = {'Hi {0.SimFirstName}': ['Ciao'],                                  # segnaposto perso
            'Bye {0.SimFirstName}': ['Rotta', 'Arrivederci {0.SimFirstName}']}  # la prima è rotta, la seconda va
    r = memory.translate_batch(m, ['Hi {0.SimFirstName}', 'Bye {0.SimFirstName}'], search=dizionario(dati), ready=PRONTO)
    assert r.translations['Bye {0.SimFirstName}'] == 'Arrivederci {0.SimFirstName}'
    assert m.inviati() == ['Hi {0.SimFirstName}']                              # quella con segnaposto perso si rifà
    assert 'scartate' in r.memory_summary and r.translations['Hi {0.SimFirstName}'] == 'IA:Hi {0.SimFirstName}'
    found = memory.lookup(['Hi {0.SimFirstName}'], dizionario(dati), PRONTO)
    assert found.rejected == {'Hi {0.SimFirstName}': ['manca {0.SimFirstName}']}


def test_dizionari_non_caricati_avviso_e_tutto_all_api():
    m = Finto()
    r = memory.translate_batch(m, ['Hello'], search=dizionario({'Hello': ['Ciao']}), ready=lambda: False)
    assert m.inviati() == ['Hello'] and r.from_memory == set()
    assert 'Dizionari non ancora caricati' in r.memory_summary


def test_memoria_disattivata():
    m = Finto()
    r = memory.translate_batch(m, ['Hello'], use_memory=False, search=dizionario({'Hello': ['Ciao']}), ready=PRONTO)
    assert m.inviati() == ['Hello'] and r.translations == {'Hello': 'IA:Hello'} and r.memory_summary == ''


def test_duplicati_e_testi_vuoti():
    m = Finto()
    r = memory.translate_batch(m, ['Hello', 'Hello', 'Nuovo', 'Nuovo', '', ' '], search=dizionario({'Hello': ['Ciao']}),
                               ready=PRONTO)
    assert m.inviati() == ['Nuovo']              # i vuoti non si inviano e non si cercano
    assert r.translations['Hello'] == 'Ciao' and r.translations['Nuovo'] == 'IA:Nuovo'
    assert r.translations[''] == '' and r.translations[' '] == ' '


def test_progresso_conta_anche_la_memoria():
    m = Finto()
    visti = []
    memory.translate_batch(m, ['a', 'b', 'c', 'd'], search=dizionario({'a': ['A'], 'b': ['B']}), ready=PRONTO,
                           on_progress=lambda x, y: visti.append((x, y)), max_items=1)
    assert visti == [(2, 4), (3, 4), (4, 4)]


def test_errore_dell_api_conserva_la_memoria():
    class Giu(Finto):
        def complete(self, s, u):
            return Completion(401, 'Chiave non valida.')

    r = memory.translate_batch(Giu(), ['Hello', 'Nuovo'], search=dizionario({'Hello': ['Ciao']}), ready=PRONTO)
    assert r.error == 'Chiave non valida.' and r.translations == {'Hello': 'Ciao'} and set(r.failed) == {'Nuovo'}


def test_opzioni_passate_al_motore():
    m = Finto()
    memory.translate_batch(m, ['a', 'b'], search=dizionario({}), ready=PRONTO, max_items=1)
    assert len(m.chiamate) == 2


# ---------- con la vera DictionariesStorage del programma

@pytest.fixture
def dizionari_veri():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from storages.dictionaries import DictionariesStorage
    storage = DictionariesStorage()
    # formato v4 dei .dct: [id, testo originale, traduzione, commento]
    storage.read_dictionary('ModUno', 4, [[1, 'Hello {0.SimFirstName}', 'Ciao {0.SimFirstName}', ''],
                                           [2, 'Same', 'Same', ''],               # uguale all'originale: ignorata
                                           [3, 'Kiss', 'Bacio', ''], [4, 'Kiss', 'Bacetto', '']])
    vecchio = app_state.dictionaries_storage
    app_state.set_dictionaries_storage(storage)
    yield storage
    app_state.set_dictionaries_storage(vecchio)


def test_con_la_vera_storage_non_ancora_caricata(dizionari_veri):
    assert dizionari_veri.loaded is False
    found = memory.lookup(['Kiss'])
    assert found.hits == {} and 'non ancora caricati' in found.warning


def test_con_la_vera_storage_caricata(dizionari_veri):
    dizionari_veri.loaded = True
    m = Finto()
    r = memory.translate_batch(m, ['Hello {0.SimFirstName}', 'Kiss', 'Same', 'Nuovo'])
    assert r.translations['Hello {0.SimFirstName}'] == 'Ciao {0.SimFirstName}'
    assert r.translations['Kiss'] == 'Bacio' and r.ambiguous == {'Kiss'}       # due traduzioni note
    assert m.inviati() == ['Same', 'Nuovo']                                      # 'Same' non è nel dizionario utile
    assert r.from_memory == {'Hello {0.SimFirstName}', 'Kiss'}
