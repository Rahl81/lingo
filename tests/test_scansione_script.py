# -*- coding: utf-8 -*-
"""Gli script .ts4script nella scansione della cartella dei mod."""

import os
import shutil
import zipfile

from test_protezioni import crea, mondo                   # noqa: F401
from test_script_ts4 import crea_script, finestra          # noqa: F401
from ts4script import read_script, write_script
from utils import mod_scan as ms
from utils import script_scan

FRASE = 'I want to see you again.'
ALTRA = 'Pick up to %d things, §%d each.'


def _scan(folder, cache=None, marks=None):
    found = ms.scan_folder(str(folder), 'ENG_US', 'ITA_IT', cache=cache, marks=marks)
    return {os.path.basename(r.path): r for r in found}


def test_script_senza_package_e_testi_da_confermare_a_parte(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'Mods' / 'Solo').mkdir(parents=True)
    crea_script(str(tmp_path / 'Mods' / 'Solo' / 'a.ts4script'))
    r = _scan(tmp_path / 'Mods')['a.ts4script']
    assert (r.status, r.total, r.to_do) == (ms.NOT_TRANSLATED, 2, 2)
    assert r.note == 'script:2:0:'


def test_le_frasi_gia_nei_package_non_contano(mondo, tmp_path, monkeypatch):      # noqa: F811
    monkeypatch.chdir(tmp_path)
    mods = tmp_path / 'Mods'
    (mods / 'Mod' / 'testi').mkdir(parents=True)
    (mods / 'Altro').mkdir()
    crea_script(str(mods / 'Mod' / 'a.ts4script'))
    crea(str(mods / 'Mod' / 'testi' / 'nome_diverso.package'), {'ENG_US': {1: FRASE}})
    crea(str(mods / 'Altro' / 'estraneo.package'), {'ENG_US': {2: ALTRA}})     # di un altro mod: non vale
    r = _scan(mods)['a.ts4script']
    assert (r.total, r.to_do) == (1, 1) and r.note == 'script:2:1:'
    crea(str(mods / 'Mod' / 'resto.package'), {'ENG_US': {3: ALTRA}})
    r = _scan(mods)['a.ts4script']
    assert r.status == ms.COMPLETE and r.to_do == 0                           # restano solo i testi da confermare


def test_copia_tradotta_riconosciuta_e_aggiornamento_segnalato(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mods = tmp_path / 'Mods'
    mods.mkdir()
    originale = crea_script(str(tmp_path / 'a.ts4script'))
    copia = str(mods / 'a.ts4script')
    write_script(originale, copia, {FRASE: 'Voglio rivederti.', ALTRA: 'Scegline %d, §%d l\'una.'})
    cache = lambda: ms.ScanCache(str(tmp_path / 'cache.json'))
    assert _scan(mods, cache())['a.ts4script'].to_do > 0 or _scan(mods, cache())['a.ts4script'].note.endswith('language')
    script_scan.ScriptDone().record(copia, 0)
    r = _scan(mods, cache())['a.ts4script']
    assert (r.status, r.to_do) == (ms.COMPLETE, 0) and r.note.endswith('lingo')
    shutil.copy(originale, copia)                                              # il creatore aggiorna il mod
    r = _scan(mods, cache())['a.ts4script']
    assert (r.status, r.to_do) == (ms.NOT_TRANSLATED, 2)


def test_segnato_come_tradotto(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'Mods').mkdir()
    path = crea_script(str(tmp_path / 'Mods' / 'a.ts4script'))
    marks = ms.ScanMarks(str(tmp_path / 'marks.json'))
    marks.mark(path)
    assert _scan(tmp_path / 'Mods', marks=marks)['a.ts4script'].status == ms.MARKED


def test_salvare_in_lingo_ricorda_la_copia(finestra):                           # noqa: F811
    from singletons.state import app_state
    from test_protezioni import traduci
    w, mod, script, _detto, tmp = finestra
    w.load(mod)
    frase = next(i for i in app_state.packages_storage.model.items if i.source == FRASE)
    traduci(frase, 'Voglio rivederti.')
    w.action_save_script.trigger()
    assert script_scan.ScriptDone().left(str(tmp / 'tradotti' / os.path.basename(script))) == 1


def test_i_testi_per_chi_programma_non_contano(tmp_path):
    from test_script_ts4 import CALL, LOAD_CONST, LOAD_NAME, POP, RETURN, _pyc
    program = [(LOAD_NAME, 0), (LOAD_CONST, 0), (CALL, 1), (POP, 0),          # descrizione di un "tunable"
               (LOAD_NAME, 1), (LOAD_CONST, 1), (CALL, 1), (POP, 0),          # registro di un mod
               (LOAD_NAME, 2), (LOAD_CONST, 2), (CALL, 1), (POP, 0),          # frase a video
               (LOAD_CONST, 3), (RETURN, 0)]
    consts = ['The sim to check the rules for.', 'Could not find the spot for this one.', 'I want to see you again.', None]
    path = str(tmp_path / 'a.ts4script')
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('a.pyc', _pyc(program, consts, ['TunableList', 'wlog', 'show']))
    assert [e.text for e in read_script(path).entries] == ['I want to see you again.']
