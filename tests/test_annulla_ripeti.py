# -*- coding: utf-8 -*-

"""Annulla e Ripeti: più passaggi, anche con molte righe insieme."""

from types import SimpleNamespace

from finestra_traduzione_aiuto import Pacchetti, nuova_riga
from singletons.state import app_state
from singletons.undo import Undo


def cambia(undo, righe, testo):
    for r in righe:
        undo.wrap(r)
        r.translate = testo
    undo.commit()


def test_annulla_e_ripeti(monkeypatch):
    righe = [nuova_riga(1, 'a'), nuova_riga(2, 'b')]
    monkeypatch.setattr(app_state, 'packages_storage', Pacchetti(righe), raising=False)
    undo = Undo()
    cambia(undo, righe, 'uno')
    cambia(undo, righe[:1], 'due')
    assert undo.available and not undo.redo_available

    undo.restore()
    undo.restore()
    assert [r.translate for r in righe] == ['a', 'b'] and undo.redo_available

    undo.redo()
    assert [r.translate for r in righe] == ['uno', 'uno']
    undo.redo()
    assert [r.translate for r in righe] == ['due', 'uno'] and not undo.redo_available

    undo.restore()
    cambia(undo, righe[1:], 'tre')          # una modifica nuova: non c'è più niente da ripetere
    assert not undo.redo_available


def test_la_stessa_riga_due_volte_nello_stesso_passaggio(monkeypatch):
    riga = nuova_riga(1, 'a')
    monkeypatch.setattr(app_state, 'packages_storage', Pacchetti([riga]), raising=False)
    undo = Undo()
    for testo in ('uno', 'due'):
        undo.wrap(riga)
        riga.translate = testo
    undo.commit()
    undo.restore()
    assert riga.translate == 'a'
    undo.redo()
    assert riga.translate == 'due'
