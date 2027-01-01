# -*- coding: utf-8 -*-
"""«Metti nel gioco»: un pulsante, copia dell'originale, e le cose da fare nel gioco."""

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

from singletons.config import config
from singletons.state import app_state
from test_protezioni import apri, mondo, traduci          # noqa: F401
from windows import put_in_game


@pytest.fixture
def finestra(mondo, monkeypatch):                          # noqa: F811
    from windows.main_window import MainWindow
    _app, mod, tmp = mondo
    w = MainWindow()
    detto, domande = [], []
    monkeypatch.setattr(put_in_game, 'tell', lambda parent, text: detto.append(text))
    monkeypatch.setattr(w, 'confirm_write', lambda path: True)
    yield w, mod, detto, domande, tmp
    app_state.packages_storage.modify(False)              # altrimenti alla chiusura chiede di salvare
    w.close()
    w.deleteLater()


def _rispondi(monkeypatch, domande, si):
    monkeypatch.setattr(put_in_game, 'ask', lambda parent, text: domande.append(text) or si)


@pytest.mark.parametrize('copia', [True, False])
def test_scrive_nel_mod_con_la_copia_dell_originale(finestra, monkeypatch, copia):
    w, mod, detto, domande, _tmp = finestra
    config.set_value('save', 'backup', copia)
    originale = open(mod, 'rb').read()
    _rispondi(monkeypatch, domande, True)
    s = apri(mod)
    traduci(s.items()[0], 'Ciao')
    w.action_put_in_game.setEnabled(True)
    w.action_put_in_game.trigger()
    assert s.read_package(mod)[1] == 'Ciao'
    assert open(mod + '.backup', 'rb').read() == originale
    assert 'mod.package.backup' in domande[0] and '2' in domande[0]          # due frasi ancora da tradurre
    assert len(detto) == 1 and 'The Sims 4' in detto[0]


def test_se_annullo_non_cambia_niente(finestra, monkeypatch):
    w, mod, detto, domande, _tmp = finestra
    originale = open(mod, 'rb').read()
    _rispondi(monkeypatch, domande, False)
    apri(mod)
    put_in_game.run(w)
    assert open(mod, 'rb').read() == originale and not os.path.exists(mod + '.backup') and not detto


def test_avvisa_se_il_mod_non_e_nella_cartella_mods(tmp_path, monkeypatch):
    monkeypatch.setattr(put_in_game.mod_scan, 'default_mods_folder', lambda: str(tmp_path / 'Mods'))
    config.set_value('scan', 'folder', '')
    assert str(tmp_path / 'Mods') not in put_in_game.next_steps(str(tmp_path / 'Mods' / 'a' / 'x.package'))
    assert str(tmp_path / 'Mods') in put_in_game.next_steps(str(tmp_path / 'Download' / 'x.package'))
    assert str(tmp_path / 'Mods') in put_in_game.next_steps(str(tmp_path / 'Mods2' / 'x.package'))
