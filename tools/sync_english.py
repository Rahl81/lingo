"""Tiene english.xml (l'elenco di riferimento delle frasi) completo: aggiunge le frasi che mancano.

Uso:  .venv/Scripts/python tools/sync_english.py
Va lanciato dopo aver aggiunto frasi a una traduzione; un test avvisa se ci si dimentica.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from engines import translation_file  # noqa: E402

if __name__ == '__main__':
    print('Frasi aggiunte a english.xml:', translation_file.sync_master())
