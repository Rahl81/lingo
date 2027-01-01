# -*- coding: utf-8 -*-
"""Controlla un file allegato su GitHub prima di metterlo in glossari/: mostra i termini buoni e quanti sono scartati.

Uso:  .venv\\Scripts\\python tools\\check_glossary.py lingo-glossary-ITA.json ITA
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engines import community  # noqa: E402

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    with open(sys.argv[1], 'rb') as fp:
        terms, rejected = community.parse(fp.read(community.MAX_BYTES + 1), sys.argv[2].upper())
    for term in terms:
        print(f'{term.en} -> {term.it}' + (f'   ({term.note})' if term.note else ''))
    print(f'Buoni: {len(terms)}   Scartati: {rejected}')
