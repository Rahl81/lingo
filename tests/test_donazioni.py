# -*- coding: utf-8 -*-
"""Pulsante Ko-fi e invito (mai insistente) di Lingo."""

import glob
import xml.etree.ElementTree as ET

from utils import icons
from utils.constants import KOFI_URL
from windows import assistant_glue


def test_indirizzo_e_icona():
    assert KOFI_URL == 'https://ko-fi.com/rahl81'
    assert 'coffee' in icons.ICONS


def test_frasi_in_tutte_le_lingue():
    frasi = set(assistant_glue.DONATE_PHRASES) | {'Support', 'Support Lingo on Ko-fi', 'Offer a coffee'}
    files = glob.glob('prefs/interface/*.xml')
    assert len(files) == 12
    for f in files:
        ctx = [c for c in ET.parse(f).getroot().findall('context') if c.get('name') == 'Donate']
        tradotte = {s.findtext('source') for c in ctx for s in c.findall('string') if s.findtext('translation')}
        assert frasi <= tradotte, f
