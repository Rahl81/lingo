# -*- coding: utf-8 -*-
"""Copia di sicurezza nella cartella scelta, e file di installazione."""
import os
import time
import zipfile

import pytest

from engines import backup, data_transfer as dt
from singletons.config import config

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(autouse=True)
def impostazioni_intatte(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'save', lambda: None)
    monkeypatch.setattr(backup, 'NOTE', str(tmp_path / 'backup_dir.txt'))
    monkeypatch.setattr(backup, 'REQUEST', str(tmp_path / 'backup_folder.txt'))
    vecchia = config.value('save', 'backup_dir')
    yield
    config.set_value('save', 'backup_dir', vecchia)


@pytest.fixture
def dati(tmp_path):
    base = tmp_path / 'programma'
    (base / 'dictionary').mkdir(parents=True)
    (base / 'dictionary' / 'mod.dct').write_bytes(b'uno')
    return dt.Targets(str(base), str(base / 'dictionary'), str(base / 'glossario_utente.yaml'),
                      str(base / 'scelte_traduzioni.yaml'))


def test_copia_solo_se_qualcosa_e_cambiato(tmp_path, dati):
    assert backup.run(dati) == ''                                    # nessuna cartella scelta
    assert backup.set_folder(str(tmp_path / 'copie'))
    prima = backup.run(dati)
    with zipfile.ZipFile(prima) as z:
        assert 'dictionary/mod.dct' in z.namelist()
    assert backup.run(dati) == ''                                    # niente di nuovo
    os.utime(os.path.join(dati.dictionaries, 'mod.dct'), (time.time() + 60,) * 2)
    time.sleep(1.1)
    assert backup.run(dati)


def test_restano_le_ultime_cinque_e_i_file_altrui(tmp_path, dati):
    cartella = tmp_path / 'copie'
    cartella.mkdir()
    (cartella / 'foto.jpg').write_bytes(b'x')
    for n in range(7):
        finta = cartella / f'Lingo_backup_2020010{n}_000000.zip'
        finta.write_bytes(b'x')
        os.utime(finta, (1000, 1000))
    backup.set_folder(str(cartella))
    assert backup.run(dati)
    assert len(backup.copies(str(cartella))) == backup.KEEP
    assert (cartella / 'foto.jpg').exists()


def test_cartella_dentro_il_programma_rifiutata():
    assert not backup.set_folder(os.path.abspath('copie'))
    assert backup.set_folder('')


def test_la_scelta_dell_installatore_si_legge_una_volta(tmp_path):
    with open(backup.REQUEST, 'w', encoding='utf-8-sig') as f:
        f.write(str(tmp_path / 'càrtella') + '\r\n')
    backup.take_installer_choice()
    assert backup.folder() == str(tmp_path / 'càrtella')
    assert not os.path.exists(backup.REQUEST) and os.path.exists(backup.NOTE)
    backup.set_folder('')
    assert not os.path.exists(backup.NOTE)


def test_installatore_e_programma_usano_lo_stesso_identificativo():
    from utils import installed
    with open(os.path.join(ROOT, 'installer', 'Lingo.iss'), encoding='utf-8-sig') as f:
        testo = f.read()
    assert 'AppId={' + installed.APP_ID in testo
    assert 'DelTree(App, ' not in testo                              # mai tutta la cartella


def test_nel_file_di_installazione_non_entrano_dati_nostri(tmp_path):
    import sys
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import make_installer
    sorgente, pronto = tmp_path / 'da', tmp_path / 'a'
    for nome in ('Lingo.exe', 'regole_it.yaml', 'glossario_utente.yaml', 'dictionary/x.dct', 'prefs/config.xml',
                 'prefs/backup_dir.txt', 'prefs/languages.xml'):
        (sorgente / nome).parent.mkdir(parents=True, exist_ok=True)
        (sorgente / nome).write_bytes(b'x')
    make_installer.stage(str(sorgente), str(pronto))
    dentro = {os.path.relpath(os.path.join(c, n), pronto).replace(os.sep, '/') for c, _d, f in os.walk(pronto) for n in f}
    assert {'Lingo.exe', 'prefs/languages.xml', 'LICENSE'} <= dentro
    assert not dentro & {'regole_it.yaml', 'glossario_utente.yaml', 'dictionary/x.dct', 'prefs/config.xml',
                         'prefs/backup_dir.txt'}


def test_le_chiavi_si_tolgono_solo_se_l_utente_lo_chiede():
    with open(os.path.join(ROOT, 'installer', 'Lingo.iss'), encoding='utf-8-sig') as f:
        testo = f.read().replace('\r\n', '\n')
    assert 'KeepKeys := True;' in testo                             # senza finestre si conservano
    assert "if not KeepKeys then\n      Exec(App + '\\Lingo.exe', '--uninstall-cleanup'" in testo
