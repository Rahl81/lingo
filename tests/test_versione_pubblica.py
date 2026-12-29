# -*- coding: utf-8 -*-
"""La versione che si pubblica non deve contenere regole, glossario, dizionari o note nostre."""

from engines import updater
from tools.export_public import is_private
from tools.make_release import included


def test_il_pacchetto_non_contiene_i_nostri_dati():
    for rel in ('regole_it.yaml', 'glossario_utente.yaml', 'scelte_traduzioni.yaml'):
        assert not included(rel)
    assert not included('dictionary' + __import__('os').sep + 'a.dct')
    assert included('Lingo.exe')


def test_la_copia_del_codice_lascia_fuori_i_file_privati():
    for rel in ('regole_it.yaml', 'CLAUDE.md', 'PIANO_FASE2.md', 'dictionary/x.dct', 'prefs/config.xml'):
        assert is_private(rel)
    assert not is_private('engines/rules.py') and not is_private('prefs/interface/italian.xml')


def test_un_aggiornamento_non_sovrascrive_le_regole_proprie():
    assert 'regole_it.yaml' in updater.USER_FILES


def test_gli_strumenti_partono_da_qualunque_cartella(tmp_path):
    import os
    import subprocess
    import sys
    tool = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'signing.py')
    done = subprocess.run([sys.executable, tool], cwd=tmp_path, capture_output=True, timeout=60)
    assert b'Traceback' not in done.stderr and b'signing.py' in done.stderr


def test_destinazione_dalla_lingua_di_windows():
    from singletons.config import destination_for
    assert destination_for('it_IT') == 'ITA_IT' and destination_for('pt_BR') == 'POR_BR'
    assert destination_for('fr-FR') == 'FRE_FR' and destination_for('zh_TW') == 'CHT_CN'
    assert destination_for('en_US') == destination_for('tr_TR') == destination_for('') == ''      # mai italiano a caso


def test_la_guida_segue_la_lingua_dell_interfaccia():
    from singletons.config import config
    from singletons.interface import interface
    from windows.guide_dialog import guide_file, read_guide
    assert guide_file() == 'GUIDE.md' and read_guide(guide_file())
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    assert guide_file() == 'GUIDA.md'
