# -*- coding: utf-8 -*-
"""Con uno script aperto basta un Salva: file di testi del mod, copia dello script e un riepilogo."""

import os

from singletons.config import config
from singletons.state import app_state
from test_protezioni import mondo, traduci                 # noqa: F401
from test_script_ts4 import finestra                       # noqa: F401
from windows import script_glue

FRASE = 'I want to see you again.'


def _frase():
    return next(i for i in app_state.packages_storage.model.items if i.source == FRASE)


def test_un_solo_salva_crea_tutto(finestra):                          # noqa: F811
    w, mod, script, detto, tmp = finestra
    w.load(mod)
    assert w.toolbar.cb_files.currentIndex() == 0              # lo script aggiunto non nasconde il .package
    traduci(_frase(), 'Voglio rivederti.')
    w.action_save.trigger()
    copia = str(tmp / 'tradotti' / os.path.basename(script))
    assert os.path.isfile(copia) and len(detto) == 1 and copia in detto[0]
    traduzione = [f for f in os.listdir(os.path.dirname(mod)) if f.endswith('.package') and f != os.path.basename(mod)]
    assert len(traduzione) == 1 and traduzione[0] in detto[0]


def test_anche_con_un_file_scelto(finestra):                          # noqa: F811
    w, mod, script, _detto, tmp = finestra
    w.load(mod)
    traduci(_frase(), 'Voglio rivederti.')
    w.toolbar.cb_files.setCurrentIndex(1)
    w.action_save.trigger()
    assert os.path.isfile(str(tmp / 'tradotti' / os.path.basename(script)))


def test_avvisa_se_lo_script_resta_da_salvare(finestra, monkeypatch):  # noqa: F811
    w, mod, script, _detto, tmp = finestra
    w.load(mod)
    domande = []
    risposta = ['cancel']
    monkeypatch.setattr(script_glue, 'ask_pending', lambda text: domande.append(text) or risposta[0])
    assert script_glue.confirm_pending(w) and not domande       # niente di tradotto: niente avviso
    traduci(_frase(), 'Voglio rivederti.')
    app_state.packages_storage.find(_frase().package).modify(True)
    assert not script_glue.confirm_pending(w) and os.path.basename(script) in domande[0]
    risposta[0] = 'yes'
    assert script_glue.confirm_pending(w)
    assert os.path.isfile(str(tmp / 'tradotti' / os.path.basename(script)))
    assert script_glue.confirm_pending(w) and len(domande) == 2   # creata la copia non chiede più


def test_la_guida_compare_solo_la_prima_volta(finestra, monkeypatch):  # noqa: F811
    w, mod, _script, detto, _tmp = finestra
    monkeypatch.setitem(config._ConfigManager__config['view'], 'script_guide', False)
    w.load(mod)
    w.load(mod)
    assert detto == [script_glue.guide_text()]
