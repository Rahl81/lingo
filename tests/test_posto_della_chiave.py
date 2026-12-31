# -*- coding: utf-8 -*-
"""La chiave di firma si cerca nella cartella nuova; dove non e' stata spostata, in quella di prima."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))


def test_dove_si_cerca_la_chiave(tmp_path):
    import os
    qui = os.getcwd()
    try:
        from signing import key_path
    finally:
        os.chdir(qui)
    nuova = tmp_path / '.rahl81-firma' / 'chiave_aggiornamenti.pem'
    prima = tmp_path / '.lingo' / 'chiave_aggiornamenti.pem'
    assert key_path(tmp_path) == nuova                 # chiave ancora da creare
    prima.parent.mkdir()
    prima.write_text('x')
    assert key_path(tmp_path) == prima                 # PC dove non e' ancora stata spostata
    nuova.parent.mkdir()
    nuova.write_text('x')
    assert key_path(tmp_path) == nuova
