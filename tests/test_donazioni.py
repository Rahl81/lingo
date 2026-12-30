# -*- coding: utf-8 -*-
"""Pulsante Ko-fi e invito (mai insistente) di Lingo."""

import glob
import xml.etree.ElementTree as ET

from utils import icons
from singletons.config import config
from utils.constants import KOFI_URL, STAR_URL
from windows import assistant_glue


def test_indirizzo_e_icona():
    assert KOFI_URL == 'https://ko-fi.com/rahl81'
    assert 'coffee' in icons.ICONS and 'star' in icons.ICONS


def test_frasi_in_tutte_le_lingue():
    frasi = set(assistant_glue.DONATE_PHRASES) | {'Support', 'Support Lingo on Ko-fi', 'Offer a coffee',
                                                 assistant_glue.STAR_PHRASE, 'Show me how'}
    files = glob.glob('prefs/interface/*.xml')
    assert len(files) == 12
    for f in files:
        ctx = [c for c in ET.parse(f).getroot().findall('context') if c.get('name') == 'Donate']
        tradotte = {s.findtext('source') for c in ctx for s in c.findall('string') if s.findtext('translation')}
        assert frasi <= tradotte, f


def test_la_stella_prende_a_volte_il_posto_del_caffe(monkeypatch):
    """Stesso invito e stessi tempi: cambia solo la frase, e il pulsante porta alla pagina giusta."""
    aperti, detti = [], []

    class Muto:
        quiet = False
        bubble = ask_box = type('B', (), {'isVisible': lambda self: False})()

        def isVisible(self):
            return True

        def say(self, testo, *a, action_label='', **k):
            detti.append((testo, action_label))

    w = assistant_glue.AssistantMixin()
    w.assistant = Muto()
    w._AssistantMixin__donate_at = 0
    monkeypatch.setattr(assistant_glue.interface, 'text', lambda contesto, testo: testo)
    monkeypatch.setattr(assistant_glue.QApplication, 'activeModalWidget', staticmethod(lambda: None))
    monkeypatch.setattr(assistant_glue.QDesktopServices, 'openUrl', lambda url: aperti.append(url.toString()))
    scelte = []
    monkeypatch.setattr(assistant_glue.random, 'choice', lambda frasi: scelte.append(frasi) or frasi[-1])
    config.set_value('assistant', 'donations', True)

    assert w.donate_tick(10) and not w.donate_tick(20)                 # nessun avviso in piu'
    w.assistant_action_clicked()
    assert detti == [(assistant_glue.STAR_PHRASE, 'Show me how')] and aperti == [STAR_URL]
    assert set(assistant_glue.DONATE_PHRASES) < set(scelte[0]) and len(scelte[0]) == len(assistant_glue.DONATE_PHRASES) + 1

    monkeypatch.setattr(assistant_glue.random, 'choice', lambda frasi: frasi[0])
    assert w.donate_tick(10 + assistant_glue.DONATE_EVERY)
    w.assistant_action_clicked()
    assert detti[-1][1] == 'Offer a coffee' and aperti[-1] == KOFI_URL

    config.set_value('assistant', 'donations', False)                  # spenti gli inviti, spenta anche la stella
    assert not w.donate_tick(10 ** 9)
