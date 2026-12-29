# -*- coding: utf-8 -*-

import os
import re
import sys

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

import engines
from engines.base import TranslationEngine, Response


@pytest.fixture(scope='module')
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class MotoreFinto(TranslationEngine):
    """Traduce Hello -> Ciao; nelle righe che contengono 'lost' butta via i segnaposto temporanei."""
    name = 'Finto'

    def translate(self, text):
        righe = []
        for r in text.split('\n'):
            r = r.replace('Hello', 'Ciao')
            if 'lost' in r:
                r = re.sub(r'\(\d+\)', '', r)
            righe.append(r)
        return Response(200, '\n'.join(righe))


@pytest.fixture
def worker_env(qapp, monkeypatch):
    import windows.translate_dialog as td
    monkeypatch.setitem(engines.ENGINES, 'finto', MotoreFinto())
    monkeypatch.setattr(td.translator, 'translate', lambda eng, txt: engines.translate('finto', txt))
    return td


def record(source):
    from storages.records import MainRecord
    from utils.constants import FLAG_UNVALIDATED
    return MainRecord(0, 1, 0, 0, source, '', FLAG_UNVALIDATED, None, None, None, None, None, [], '')


def esegui(td, chunk):
    w = td.BatchTranslateWorker(chunk, 'Finto')
    avvisi = []
    w.signals.warning.connect(avvisi.append)
    w.run()
    return avvisi


def test_riga_per_riga_ok_e_riga_da_rivedere(worker_env):
    from utils.constants import FLAG_VALIDATED, FLAG_PROGRESS
    buona, persa = record('Hello {0.SimFirstName}'), record('Hello lost {0.SimFirstName}')

    assert esegui(worker_env, buona) == []
    assert buona.translate == 'Ciao {0.SimFirstName}' and buona.flag == FLAG_VALIDATED

    # il motore butta via il codice: il programma traduce le parole e lo rimette al suo posto
    assert esegui(worker_env, persa) == []
    assert persa.translate == 'Ciao lost {0.SimFirstName}' and persa.flag == FLAG_VALIDATED

    spezzata = record('Hello lost {0.SimFirstName} friend')
    avvisi = esegui(worker_env, spezzata)                  # tradotta in due parti: i codici ci sono, ma va riletta
    assert spezzata.translate == 'Ciao lost {0.SimFirstName} friend' and spezzata.flag == FLAG_PROGRESS
    assert len(avvisi) == 1 and 'pezzi' in avvisi[0]


def test_multilinea_controlla_ogni_riga(worker_env):
    from utils.constants import FLAG_VALIDATED, FLAG_PROGRESS
    righe = [record('Hello {0.SimFirstName}'), record('Hello lost {0.SimFirstName}'), record('Hello <b>you</b>')]

    avvisi = esegui(worker_env, righe)

    assert [r.translate for r in righe][0] == 'Ciao {0.SimFirstName}'
    assert righe[2].translate == 'Ciao <b>you</b>'
    assert righe[1].translate == 'Ciao lost {0.SimFirstName}'
    assert [r.flag for r in righe] == [FLAG_VALIDATED] * 3 and avvisi == []
