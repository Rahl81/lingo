# -*- coding: utf-8 -*-

import json

import pytest
from PySide6.QtCore import QCoreApplication

from engines import memory
from engines.ai_base import AiEngine, Completion
from packer.resource import ResourceID
from singletons.config import config
from singletons.state import app_state
from storages.records import MainRecord
from utils.constants import FLAG_UNVALIDATED, FLAG_TRANSLATED, FLAG_VALIDATED


class Finto(AiEngine):
    name = 'FintoScratch'

    def __init__(self):
        self.inviati = []

    def complete(self, system_prompt, user_message):
        d = json.loads(user_message)
        self.inviati += list(d.values())
        return Completion(200, json.dumps({k: 'MOTORE:' + v for k, v in d.items()}), 1, 1, 'stop')


def riga(n, source):
    rid = ResourceID(group=0x80000000, type=0x220557DA, instance=0x00AABBCCDDEEFF11)
    return MainRecord(n, n, rid.instance, rid.group, source, source, FLAG_UNVALIDATED, rid, rid, 'pkg', None, None, (n,) * 4, '')


class Storage:
    current_package = None
    current_instance = 0

    def __init__(self, righe):
        self.righe = righe

    def items(self, **k):
        return self.righe

    def find(self, key):
        class P:
            modified = False

            def modify(self, *a):
                pass
        return P()


@pytest.fixture
def ambiente(monkeypatch):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    righe = [riga(1, 'Open'), riga(2, 'Close')]
    monkeypatch.setattr(app_state, 'packages_storage', Storage(righe), raising=False)
    monkeypatch.setattr(app_state, 'tableview', type('T', (), {'refresh': lambda s: None, 'selected_items': lambda s: []})(), raising=False)
    motore = Finto()
    import engines
    monkeypatch.setattr(engines, 'get_engine', lambda nome: motore)
    chiamate = []

    def lookup_finto(testi, *a, **k):
        chiamate.append(list(testi))
        return memory.MemoryLookup(hits={'Open': 'DIZIONARIO:Apri'}, to_translate=[t for t in testi if t != 'Open'])
    monkeypatch.setattr(memory, 'lookup', lookup_finto)
    from windows.translate_dialog import TranslateDialog
    d = TranslateDialog()
    d.rb_all.setChecked(True)
    return d, righe, motore, chiamate


def attendi(d):
    d._TranslateDialog__pool.waitForDone(10000)
    QCoreApplication.processEvents()


def test_di_solito_si_usa_il_dizionario(ambiente):
    d, righe, motore, chiamate = ambiente
    d.cb_skip_dict.setChecked(False)
    d.translate()
    attendi(d)
    assert chiamate and righe[0].translate == 'DIZIONARIO:Apri'          # preso dal dizionario
    assert motore.inviati == ['Close'] and righe[1].translate == 'Motore:Close'


def test_da_zero_non_guarda_i_dizionari_e_traduce_tutto(ambiente):
    d, righe, motore, chiamate = ambiente
    d.cb_skip_dict.setChecked(True)
    d.translate()
    attendi(d)
    assert chiamate == []                                                 # nessuna ricerca nei dizionari
    assert sorted(motore.inviati) == ['Close', 'Open']
    assert [r.translate for r in righe] == ['Motore:Open', 'Motore:Close']
    assert all(r.flag == FLAG_VALIDATED for r in righe)


def test_la_scelta_resta_salvata(ambiente):
    d, *_ = ambiente
    d.cb_skip_dict.setChecked(True)
    d.change_skip_dict()
    assert config.value('translation', 'skip_dictionaries') is True
    d.cb_skip_dict.setChecked(False)
    d.change_skip_dict()
    assert config.value('translation', 'skip_dictionaries') is False


def test_testo_italiano():
    from singletons.interface import interface
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    assert interface.text('TranslateDialog', 'Translate from scratch (do not use the dictionaries)') == 'Traduci da zero (non usare i dizionari)'


def test_traduzione_automatica_convalida_subito_di_serie(ambiente):
    from utils.constants import FLAG_VALIDATED
    d, righe, motore, chiamate = ambiente
    assert config.value('translation', 'auto_validate') is True            # di serie, come il programma originale
    d.cb_skip_dict.setChecked(True)
    d.translate()
    attendi(d)
    assert all(r.flag == FLAG_VALIDATED for r in righe)


def test_opzione_spenta_le_righe_restano_tradotte(ambiente):
    d, righe, motore, chiamate = ambiente
    config.set_value('translation', 'auto_validate', False)
    try:
        d.cb_skip_dict.setChecked(True)
        d.translate()
        attendi(d)
        assert all(r.flag == FLAG_TRANSLATED for r in righe)
    finally:
        config.set_value('translation', 'auto_validate', True)


def test_tradurre_dal_tasto_destro_convalida_come_il_menu(monkeypatch):
    """Il comando 'Tradurre' sulle righe selezionate usa la stessa regola della Traduzione Automatica."""
    from finestra_traduzione_aiuto import traduci_dal_tasto_destro
    from engines.base import Response
    from utils.constants import FLAG_PROGRESS, FLAG_VALIDATED
    righe, _testo, _html = traduci_dal_tasto_destro(monkeypatch, ['Open', 'Close', 'Save'], {
        'Open': Response(200, 'Apri', ()), 'Close': Response(200, 'Chiudi', ('segnaposto',)), 'Save': Response(200, 'Salva', ())})
    assert [r.translate for r in righe] == ['Apri', 'Chiudi', 'Salva']
    assert [r.flag for r in righe] == [FLAG_VALIDATED, FLAG_PROGRESS, FLAG_VALIDATED]    # con problemi: da rivedere


# --- codici interni del mod (segnalazione 3 su GitHub) ---------------------------------------------------------------

CODICE = 'Tralfaz_Boss_XMLInject_Ambient_Bedtime_STBL'


def test_da_zero_i_codici_interni_non_vanno_al_motore(ambiente):
    d, righe, motore, chiamate = ambiente
    righe += [riga(3, CODICE), riga(4, CODICE)]
    righe[3].translate = 'Tralfaz_Capo_XMLInject_Ora_Della_Nanna'           # rovinato da una traduzione di prima
    d.translate(from_scratch=True)
    attendi(d)
    assert chiamate == [] and sorted(motore.inviati) == ['Close', 'Open']
    assert [r.translate for r in righe] == ['Motore:Open', 'Motore:Close', CODICE, CODICE]
    assert all(r.flag != FLAG_UNVALIDATED for r in righe)


def test_da_zero_con_soli_codici_il_motore_non_parte(ambiente):
    d, righe, motore, _chiamate = ambiente
    righe[:] = [riga(1, CODICE)]
    d.translate(from_scratch=True)
    attendi(d)
    assert motore.inviati == [] and righe[0].translate == CODICE


def test_dal_tasto_destro_i_codici_restano(ambiente, monkeypatch):
    d, righe, motore, _chiamate = ambiente
    righe.append(riga(3, CODICE))
    monkeypatch.setattr(app_state.tableview.__class__, 'selected_items', lambda s: [righe[0], righe[2]])
    d.rb_selection.setChecked(True)
    d.translate(from_scratch=True)
    attendi(d)
    assert motore.inviati == ['Open'] and righe[2].translate == CODICE


def test_normale_un_codice_gia_tradotto_a_mano_resta(ambiente, monkeypatch):
    d, righe, motore, _chiamate = ambiente
    monkeypatch.undo()                                                    # qui serve la ricerca vera
    righe = [riga(1, CODICE), riga(2, CODICE)]
    righe[0].translate = 'Ora della nanna'
    found = memory.lookup([CODICE], search=lambda t: [], ready=lambda: True)
    assert memory.apply_to_items(righe, found) == []
    assert [r.translate for r in righe] == ['Ora della nanna', CODICE]


def test_senza_memoria_i_codici_restano_e_vince_la_scelta_dell_utente(monkeypatch):
    motore = Finto()
    r = memory.translate_batch(motore, [CODICE, 'Open'], use_memory=False)
    assert motore.inviati == ['Open'] and r.translations[CODICE] == CODICE
    monkeypatch.setattr(memory.obey, 'imposed', lambda s, d=None: 'Nanna' if s == CODICE else None)
    assert memory.from_scratch([CODICE]).hits == {CODICE: 'Nanna'}
