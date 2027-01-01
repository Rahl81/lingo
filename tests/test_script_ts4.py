# -*- coding: utf-8 -*-
"""Testi degli script .ts4script: lettura senza eseguirli, copia tradotta, originale intatto.

Lo script di prova è costruito qui, byte per byte come lo scriverebbe Python 3.7."""

import os
import struct
import zipfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

from singletons.config import config
from singletons.state import app_state
from test_assistente import distruggi
from test_protezioni import mondo, traduci               # noqa: F401
from ts4script import SCRIPT_TYPE, Ts4Error, read_script, write_script
from ts4script.bytecode import MAGIC_37, load_pyc
from windows import script_glue

LOAD_CONST, STORE_NAME, LOAD_NAME, CALL, POP, COMPARE, RETURN = 100, 90, 101, 131, 1, 107, 83


def _text(value):
    data = value.encode('utf-8')
    return b'u' + struct.pack('<i', len(data)) + data


def _tuple(items):
    return b')' + bytes([len(items)]) + b''.join(items)


def _pyc(program, consts, names):
    code = bytes(b for step in program for b in step)
    body = (b'c' + struct.pack('<5i', 0, 0, 0, 4, 64) + b's' + struct.pack('<i', len(code)) + code
            + _tuple([_text(c) if c is not None else b'N' for c in consts])
            + _tuple([_text(n) for n in names]) + _tuple([]) + _tuple([]) + _tuple([])
            + _text('x.py') + _text('<module>') + struct.pack('<i', 1) + b's' + struct.pack('<i', 0))
    return MAGIC_37 + bytes(12) + body


CONSTS = ['Notes for the author only.', 'I want to see you again.', 'Banana', 'portfolio: saved',
          'Pick up to %d things, §%d each.', 'Kiwi', '%d client%s today', None]


def _program():
    steps = [(LOAD_CONST, 0), (STORE_NAME, 0),                                  # descrizione
             (LOAD_NAME, 1), (LOAD_CONST, 1), (CALL, 1), (POP, 0),              # frase mostrata
             (LOAD_NAME, 2), (LOAD_CONST, 2), (COMPARE, 2), (POP, 0),           # parola che serve al mod
             (LOAD_NAME, 3), (LOAD_CONST, 3), (CALL, 1), (POP, 0),              # registro
             (LOAD_NAME, 1), (LOAD_CONST, 4), (CALL, 1), (POP, 0),
             (LOAD_NAME, 1), (LOAD_CONST, 5), (CALL, 1), (POP, 0),              # parola sola
             (LOAD_NAME, 1), (LOAD_CONST, 6), (CALL, 1), (POP, 0),
             (LOAD_NAME, 1), (LOAD_CONST, 2), (CALL, 1), (POP, 0),              # la stessa, anche mostrata
             (LOAD_CONST, 7), (RETURN, 0)]
    return steps


def crea_script(path):
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('mod/menu.pyc', _pyc(_program(), CONSTS, ['__doc__', 'show', 'fruit', 'log']))
        z.writestr('readme.txt', 'non toccare')
    return path


def _testi(path):
    with zipfile.ZipFile(path) as z:
        return load_pyc(z.read('mod/menu.pyc')).consts


def test_legge_solo_quello_che_vede_il_giocatore(tmp_path):
    script = read_script(crea_script(str(tmp_path / 'a.ts4script')))
    stati = {e.text: e.status for e in script.entries}
    assert stati == {'I want to see you again.': 'sure', 'Pick up to %d things, §%d each.': 'sure',
                     'Kiwi': 'doubt', '%d client%s today': 'doubt'}
    assert script.internal == 1                                    # Banana


def test_copia_tradotta_e_originale_intatto(tmp_path):
    originale = crea_script(str(tmp_path / 'a.ts4script'))
    prima = open(originale, 'rb').read()
    copia = str(tmp_path / 'fuori' / 'a.ts4script')
    scritti, rifiutati = write_script(originale, copia, {
        'I want to see you again.': 'Voglio rivederti, è {M0.o}{F0.a}.',
        'Pick up to %d things, §%d each.': 'Scegline %d.',          # manca un codice: resta in inglese
        '%d client%s today': '%d clienti%.0s oggi'})
    assert scritti == 2 and rifiutati == ['Pick up to %d things, §%d each.']
    assert open(originale, 'rb').read() == prima
    attesi = list(CONSTS)
    attesi[1], attesi[6] = 'Voglio rivederti, è o/a.', '%d clienti%.0s oggi'
    assert list(_testi(copia)) == attesi
    with zipfile.ZipFile(copia) as z:
        assert z.read('readme.txt') == b'non toccare'


def test_non_scrive_sopra_l_originale(tmp_path):
    originale = crea_script(str(tmp_path / 'a.ts4script'))
    with pytest.raises(Ts4Error):
        write_script(originale, originale, {'I want to see you again.': 'Ciao.'})


def test_versione_non_supportata(tmp_path):
    path = str(tmp_path / 'b.ts4script')
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('x.pyc', b'\x55\x0d\x0d\x0a' + bytes(40))
    with pytest.raises(Ts4Error):
        read_script(path)


@pytest.fixture
def finestra(mondo, monkeypatch, tmp_path):                  # noqa: F811
    from windows.main_window import MainWindow
    _app, mod, _tmp = mondo
    script = crea_script(os.path.splitext(mod)[0] + '.ts4script')
    detto = []
    monkeypatch.setattr(script_glue, 'ask', lambda text: True)
    monkeypatch.setattr(script_glue, 'tell', detto.append)
    monkeypatch.setattr(script_glue, 'ask_pending', lambda text: 'no')
    monkeypatch.setitem(config._ConfigManager__config['view'], 'script_guide', True)
    monkeypatch.setattr(script_glue, 'show_folder', lambda path: None)
    monkeypatch.setattr(script_glue, 'folder_for', lambda package: str(tmp_path / 'tradotti'))
    w = MainWindow()
    monkeypatch.setattr(w, 'confirm_write', lambda path: True)
    yield w, mod, script, detto, tmp_path
    app_state.packages_storage.modify(False)
    w.close()
    distruggi(w)


def test_script_nella_stessa_tabella_e_salvataggio(finestra):
    w, mod, script, detto, tmp = finestra
    prima = open(script, 'rb').read()
    w.load(mod)
    s = app_state.packages_storage
    righe = [i for i in s.model.items if i.resource.type == SCRIPT_TYPE]
    assert len(righe) == 4 and len(s.scripts) == 1
    assert sum(s.doubtful(i) for i in righe) == 2
    assert w.action_save_script.isEnabled() and w.action_finalize.isEnabled()
    frase = next(i for i in righe if i.source.startswith('I want'))
    traduci(frase, 'Voglio rivederti.')
    w.action_save_script.trigger()
    assert 'Voglio rivederti.' in _testi(str(tmp / 'tradotti' / os.path.basename(script)))
    assert open(script, 'rb').read() == prima and len(detto) == 1
    # il .package non riceve tabelle dallo script
    assert all(rid.type != SCRIPT_TYPE for rid in s.get_stbl(convert=False))


def test_il_dizionario_dello_script_si_ritrova(finestra):
    w, mod, _script, _detto, _tmp = finestra
    w.load(mod)
    s = app_state.packages_storage
    frase = next(i for i in s.model.items if i.source.startswith('I want'))
    traduci(frase, 'Voglio rivederti.')
    w.action_save_script.trigger()
    app_state.dictionaries_storage.load()
    w.load(mod)
    frase = next(i for i in s.model.items if i.source.startswith('I want'))
    assert frase.translate == 'Voglio rivederti.'
