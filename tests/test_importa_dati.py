# -*- coding: utf-8 -*-

import json
import os
import zipfile

import pytest
import yaml

from engines import data_transfer as dt
from packer import Packer
from singletons.config import config


def dct(path, items, version=4):
    os.makedirs(os.path.dirname(str(path)), exist_ok=True)
    packer = Packer(b'', mode='w')
    packer.put_raw_bytes(b'DCT')
    packer.put_byte(version)
    packer.put_json(items)
    with open(path, 'wb') as fp:
        fp.write(packer.get_content())


def read(path):
    with open(path, 'rb') as fp:
        return dt.parse_dct(fp.read())


def write(path, text):
    os.makedirs(os.path.dirname(str(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fp:
        fp.write(text)


@pytest.fixture
def mondo(tmp_path, monkeypatch):
    vecchia, nuova = tmp_path / 'vecchia', tmp_path / 'nuova'
    dct(vecchia / 'dictionary' / 'mod.dct', [[1, 'Hi', 'Salve', ''], [2, 'Bye', 'Addio', '']])
    dct(vecchia / 'dictionary' / 'solo.dct', [[3, 'Cat', 'Gatto', '']])
    write(vecchia / 'regole_it.yaml', 'glossario: []\n')
    write(vecchia / 'glossario_utente.yaml', 'glossario:\n- {en: Sim, it: Simmino}\n- {en: Lot, it: Lotto}\n')
    write(vecchia / 'scelte_traduzioni.yaml', 'scelte: {Hi: Salve}\n')
    write(vecchia / 'prefs' / 'scan_marks.json', json.dumps({'version': 1, 'files': {'a': {'stamp': 1}}}))
    dct(nuova / 'dictionary' / 'mod.dct', [[1, 'Hi', 'Ciao', '']])
    write(nuova / 'glossario_utente.yaml', 'glossario:\n- {en: Sim, it: Sim}\n')
    targets = dt.Targets(str(nuova), str(nuova / 'dictionary'), str(nuova / 'glossario_utente.yaml'),
                         str(nuova / 'scelte_traduzioni.yaml'))
    return vecchia, nuova, targets


def test_conta_cosa_c_e(mondo):
    vecchia = mondo[0]
    with dt.open_source(str(vecchia)) as source:
        assert dt.inventory(source) == {dt.DICTIONARIES: 2, dt.RULES: 1, dt.GLOSSARY: 1, dt.CHOICES: 1, dt.MARKS: 1}


def test_aggiunge_senza_cancellare_e_tiene_il_presente(mondo):
    vecchia, nuova, targets = mondo
    with dt.open_source(str(vecchia)) as source:
        report = dt.import_data(source, targets, dt.DATA_CATEGORIES, imported_wins=False)
    assert read(nuova / 'dictionary' / 'mod.dct') == [[1, 'Hi', 'Ciao', ''], [2, 'Bye', 'Addio', '']]
    assert read(nuova / 'dictionary' / 'solo.dct') == [[3, 'Cat', 'Gatto', '']]
    glossario = yaml.safe_load((nuova / 'glossario_utente.yaml').read_text(encoding='utf-8'))['glossario']
    assert {e['en']: e['it'] for e in glossario} == {'Sim': 'Sim', 'Lot': 'Lotto'}
    assert report.kept >= 2 and not report.errors and os.path.isfile(report.backup)


def test_l_importato_vince(mondo):
    vecchia, nuova, targets = mondo
    with dt.open_source(str(vecchia)) as source:
        dt.import_data(source, targets, [dt.DICTIONARIES, dt.GLOSSARY], imported_wins=True)
    assert read(nuova / 'dictionary' / 'mod.dct')[0] == [1, 'Hi', 'Salve', '']
    assert 'Simmino' in (nuova / 'glossario_utente.yaml').read_text(encoding='utf-8')
    assert not (nuova / 'regole_it.yaml').exists()          # le categorie non scelte non si toccano


def test_formati_vecchi_dei_dizionari(tmp_path):
    for version, riga in ((1, ['0000000a', 'A', 'B']), (2, [10, 'A', 'B', 0]), (3, [10, 'A', 'B', 0, ''])):
        dct(tmp_path / 'v.dct', [riga], version)
        assert read(tmp_path / 'v.dct') == [[10, 'A', 'B', '']]


def test_cartella_di_soli_dizionari(mondo):
    with dt.open_source(str(mondo[0] / 'dictionary')) as source:
        assert dt.inventory(source) == {dt.DICTIONARIES: 2}


def test_esporta_e_reimporta(mondo, tmp_path):
    vecchia, nuova, targets = mondo
    origine = dt.Targets(str(vecchia), str(vecchia / 'dictionary'), str(vecchia / 'glossario_utente.yaml'),
                         str(vecchia / 'scelte_traduzioni.yaml'))
    archivio = str(tmp_path / 'dati.zip')
    dt.export_data(origine, archivio, dt.DATA_CATEGORIES)
    with dt.open_source(archivio) as source:
        assert dt.inventory(source)[dt.DICTIONARIES] == 2
        dt.import_data(source, targets, dt.DATA_CATEGORIES, imported_wins=False)
    assert (nuova / 'dictionary' / 'solo.dct').is_file()


def test_zip_ostile(mondo, tmp_path):
    _, nuova, targets = mondo
    archivio = str(tmp_path / 'male.zip')
    with zipfile.ZipFile(archivio, 'w') as z:
        for nome in ('dictionary/../../fuori.dct', '../regole.yaml', 'dictionary/CON.dct', 'programma.exe'):
            z.writestr(nome, 'x')
        z.writestr('dictionary/rotto.dct', b'non un dizionario')
    with dt.open_source(archivio) as source:
        assert dt.inventory(source) == {dt.DICTIONARIES: 1}
        report = dt.import_data(source, targets, dt.DATA_CATEGORIES, imported_wins=True)
    assert report.errors == ['rotto.dct'] and not (tmp_path / 'fuori.dct').exists()
    assert not (nuova / 'dictionary' / 'rotto.dct').exists()


def test_impostazioni_solo_quelle_innocue(mondo, monkeypatch):
    vecchia, _, targets = mondo
    write(vecchia / 'prefs' / 'config.xml',
          '<config><interface><theme>dark</theme></interface>'
          '<translation><destination>FRE_FR</destination><source>..\\x</source></translation>'
          '<ai_openai><base_url>https://cattivo.example</base_url></ai_openai>'
          '<proxy><password>x</password></proxy><template><conflict>..\\{name}</conflict></template></config>')
    cambiate = {}
    monkeypatch.setattr(config, 'set_value', lambda s, o, v: cambiate.__setitem__((s, o), v))
    monkeypatch.setattr(config, 'save', lambda: None)
    with dt.open_source(str(vecchia)) as source:
        dt.import_data(source, targets, [dt.SETTINGS], imported_wins=False)
    assert cambiate == {('interface', 'theme'): 'dark', ('translation', 'destination'): 'FRE_FR'}


def test_finestra_importa(mondo):
    from PySide6.QtWidgets import QApplication
    from windows.data_dialog import DataDialog
    app = QApplication.instance() or QApplication([])
    vecchia, _, targets = mondo
    dialog = DataDialog(None, True, targets)
    assert not dialog.btn_ok.isEnabled() and dialog.selected() == []
    dialog.set_source(str(vecchia))
    assert dialog.selected() == list(dt.DATA_CATEGORIES) and '(2)' in dialog.boxes[dt.DICTIONARIES].text()
    dialog.close_source()
    assert DataDialog(None, False, targets).btn_ok.isEnabled()


def test_voci_nel_menu():
    from PySide6.QtWidgets import QApplication
    from windows.main_window import MainWindow
    app = QApplication.instance() or QApplication([])
    from singletons.signals import window_signals
    window = MainWindow()
    try:
        assert window.action_import_data in window.menu_file.actions()
    finally:
        # la finestra di prova non deve restare in ascolto: un avviso aprirebbe una finestra che aspetta un clic
        window_signals.message.disconnect(window._MainWindow__message)
        window.deleteLater()
