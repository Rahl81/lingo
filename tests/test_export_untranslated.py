# -*- coding: utf-8 -*-

import json
import os

import pytest

from packer.resource import ResourceID
from singletons.state import app_state
from storages.records import MainRecord
from utils.constants import FLAG_UNVALIDATED, FLAG_TRANSLATED, FLAG_VALIDATED, FLAG_PROGRESS, EXPORT_JSON_S4S, \
    EXPORT_XML, EXPORT_XML_DP, EXPORT_BINARY_S4S, EXPORT_STBL


def riga(n, source, translate, flag):
    rid = ResourceID(group=0x80000000, type=0x220557DA, instance=0x00AABBCCDDEEFF11)
    return MainRecord(n, n, rid.instance, rid.group, source, translate, flag, rid, rid, 'pkg', None, None, (n,) * 4, '')


class Storage:
    current_package = None
    current_instance = 0

    def __init__(self, righe):
        self.righe = righe

    def items(self, **k):
        return self.righe

    def find(self, key):
        class Pacchetto:
            modified = False

            def modify(self, *a):
                pass
        return Pacchetto()


class Tabella:
    def __init__(self, selezione=()):
        self.selezione = list(selezione)

    def selected_items(self):
        return self.selezione


@pytest.fixture
def ambiente(qapp, monkeypatch, tmp_path):
    righe = [riga(1, 'Open', 'Open', FLAG_UNVALIDATED), riga(2, 'Close', 'Chiudi', FLAG_TRANSLATED),
             riga(3, 'Save', 'Salva', FLAG_VALIDATED), riga(4, 'Exit', 'Esci?', FLAG_PROGRESS),
             riga(5, 'Undo', 'Undo', FLAG_UNVALIDATED)]
    monkeypatch.setattr(app_state, 'packages_storage', Storage(righe), raising=False)
    tab = Tabella()
    monkeypatch.setattr(app_state, 'tableview', tab, raising=False)
    import windows.export_dialog as ed
    uscita = str(tmp_path / 'out')
    for nome in ('save_json', 'save_xml', 'save_binary', 'save_stbl'):
        monkeypatch.setattr(ed, nome, lambda *a, _u=uscita, **k: _u)
    cartella = tmp_path / 'cartella'
    cartella.mkdir()
    monkeypatch.setattr(ed, 'opendir', lambda *a, **k: str(cartella))      # nessuna finestra vera nei test
    messaggi = []
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: messaggi.append(a[-1]))
    dlg = ed.ExportDialog()
    return dlg, righe, tab, uscita, messaggi


def esporta(dlg, formato):
    dlg._ExportDialog__export = formato
    dlg.export()


def chiavi_json(uscita):
    return [e['Key'] for e in json.load(open(uscita, encoding='utf-8'))['Entries']]


@pytest.fixture
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_solo_non_tradotte(ambiente):
    dlg, righe, tab, uscita, msg = ambiente
    dlg.rb_untranslated.setChecked(True)
    esporta(dlg, EXPORT_JSON_S4S)
    assert chiavi_json(uscita) == ['0x00000001', '0x00000005']           # Open e Undo, niente altro
    valori = [e['Value'] for e in json.load(open(uscita, encoding='utf-8'))['Entries']]
    assert valori == ['Open', 'Undo']                                     # il testo originale, pronto da tradurre


def test_scelta_predefinita_resta_tutto_tranne_non_tradotte(ambiente):
    dlg, righe, tab, uscita, msg = ambiente
    assert dlg.rb_translated.isChecked()
    esporta(dlg, EXPORT_JSON_S4S)
    assert chiavi_json(uscita) == ['0x00000002', '0x00000003', '0x00000004']


def test_tutto(ambiente):
    dlg, righe, tab, uscita, msg = ambiente
    dlg.rb_all.setChecked(True)
    esporta(dlg, EXPORT_JSON_S4S)
    assert len(chiavi_json(uscita)) == 5


def test_selezione_di_righe_non_tradotte_non_esce_piu_vuota(ambiente):
    dlg, righe, tab, uscita, msg = ambiente
    tab.selezione = [righe[0]]
    dlg.rb_selection.setChecked(True)
    esporta(dlg, EXPORT_JSON_S4S)
    assert chiavi_json(uscita) == ['0x00000001']


def test_niente_da_esportare_avvisa_e_non_scrive(ambiente):
    dlg, righe, tab, uscita, msg = ambiente
    for r in righe:
        r.flag = FLAG_TRANSLATED
    dlg.rb_untranslated.setChecked(True)
    esporta(dlg, EXPORT_JSON_S4S)
    assert not os.path.exists(uscita) and len(msg) == 1


@pytest.mark.parametrize('formato', [EXPORT_XML, EXPORT_XML_DP, EXPORT_BINARY_S4S, EXPORT_STBL])
def test_vale_per_tutti_i_formati(ambiente, formato):
    dlg, righe, tab, uscita, msg = ambiente
    dlg.rb_untranslated.setChecked(True)
    esporta(dlg, formato)
    cartella = os.path.join(os.path.dirname(uscita), 'cartella')
    dati = b''.join(open(os.path.join(cartella, f), 'rb').read() for f in os.listdir(cartella)) \
        if formato == EXPORT_STBL else open(uscita, 'rb').read()
    assert dati and (b'Open' in dati and b'Undo' in dati and b'Chiudi' not in dati and b'Salva' not in dati)


def test_testo_italiano_della_nuova_scelta():
    from singletons.config import config
    from singletons.interface import interface
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    assert interface.text('ExportDialog', 'Only untranslated strings') == 'Solo le stringhe non tradotte'


def test_giro_completo_esporta_non_tradotte_traduci_e_reimporta(ambiente, monkeypatch):
    """Il file con le sole righe non tradotte, tradotto fuori dal programma, si reimporta senza toccare le altre."""
    dlg, righe, tab, uscita, msg = ambiente
    dlg.rb_untranslated.setChecked(True)
    esporta(dlg, EXPORT_JSON_S4S)

    dati = json.load(open(uscita, encoding='utf-8'))
    for e in dati['Entries']:
        e['Value'] = {'Open': 'Apri', 'Undo': 'Annulla'}[e['Value']]     # il traduttore lavora solo su queste due
    json.dump(dati, open(uscita + '.json', 'w', encoding='utf-8'), ensure_ascii=False)

    from storages.packages import PackagesStorage
    from windows.import_dialog import ImportDialog
    Storage.read_json = staticmethod(PackagesStorage.read_json)
    d = ImportDialog()
    d.filename = uscita + '.json'
    d.rb_all.setChecked(True)
    d.translate()

    assert [(r.source, r.translate, r.flag) for r in righe] == [
        ('Open', 'Apri', FLAG_VALIDATED), ('Close', 'Chiudi', FLAG_TRANSLATED), ('Save', 'Salva', FLAG_VALIDATED),
        ('Exit', 'Esci?', FLAG_PROGRESS), ('Undo', 'Annulla', FLAG_VALIDATED)]


# --- 2.0.2 -------------------------------------------------------------------------------------------------------------

def test_binario_in_un_file_solo_contiene_tutte_le_tabelle(ambiente):
    """Prima usciva soltanto la prima tabella e le righe delle altre andavano perse senza avviso."""
    from packer.stbl import Stbl
    dlg, righe, tab, uscita, msg = ambiente
    altra = ResourceID(group=0x80000000, type=0x220557DA, instance=0x00AABBCCDDEEFF22)
    righe[4] = MainRecord(5, 5, altra.instance, altra.group, 'Undo', 'Undo', FLAG_UNVALIDATED, altra, altra, 'pkg', None, None,
                          (5,) * 4, '')
    dlg.rb_all.setChecked(True)
    esporta(dlg, EXPORT_BINARY_S4S)
    assert Stbl(altra, open(uscita, 'rb').read()).strings == {
        1: 'Open', 2: 'Chiudi', 3: 'Salva', 4: 'Esci?', 5: 'Undo'}


def test_accanto_a_ogni_scelta_quante_righe_escono(ambiente):
    dlg, righe, tab, uscita, msg = ambiente
    tab.selezione = righe[:3]
    dlg.show_counts()
    assert [b.text().rsplit('(', 1)[1] for b in (dlg.rb_all, dlg.rb_translated, dlg.rb_untranslated, dlg.rb_selection)] \
        == ['5)', '3)', '2)', '3)']
    dlg.show_counts()                                                    # riaprendo il conto non si ripete
    assert dlg.rb_all.text().count('(5)') == 1
