# -*- coding: utf-8 -*-
"""Finestra Aiuto: schede, voci che fanno partire le azioni giuste, novita', traduttori, colori leggibili, tastiera."""

import os
import re
import xml.etree.ElementTree as ET

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from singletons.config import config
from singletons.interface import interface
from themes import palettes
from utils.constants import APP_VERSION, PROJECT_REPO

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACTIONS = {'guide': 'action_guide', 'log': 'action_export_log', 'update': 'action_check_updates',
           'coffee': 'action_donate', 'privacy': 'action_privacy'}


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def lingua(monkeypatch):
    monkeypatch.chdir(ROOT)
    prima = config.value('interface', 'language')

    def cambia(code):
        config.set_value('interface', 'language', code)
        interface.reload()
    cambia('it_IT')
    yield cambia
    config.set_value('interface', 'language', prima)
    interface.reload()


@pytest.fixture
def finestra(app, lingua):
    from windows.help_dialog import HelpDialog
    genitore = QWidget()
    genitore.partite = []
    for name in ACTIONS.values():
        azione = QAction(genitore)
        azione.triggered.connect(lambda _=False, n=name: genitore.partite.append(n))
        setattr(genitore, name, azione)
    d = HelpDialog(genitore)
    d.genitore = genitore
    yield d
    d.close()
    genitore.deleteLater()


def test_tre_schede_e_il_fumetto_cambia(finestra):
    d = finestra
    assert [d.tabs.tabText(i) for i in range(3)] == ['Aiuto', 'Novità', "Chi c'è dietro Lingo"]
    frasi = []
    for i in range(3):
        d.tabs.setCurrentIndex(i)
        assert d.pages.currentIndex() == i
        frasi.append(d.bubble.label.text())
    assert frasi[0].startswith('Ciao, sono Lingo!') and len(set(frasi)) == 3
    assert d.lbl_version.text() == f'Versione {APP_VERSION}'


def test_le_voci_fanno_partire_le_azioni_del_programma(finestra):
    for chiave, azione in ACTIONS.items():
        finestra.genitore.partite.clear()
        finestra.rows[chiave].click()
        assert finestra.genitore.partite == [azione], chiave
    finestra.rows['news'].click()
    assert finestra.tabs.currentIndex() == 1


def test_i_collegamenti_portano_alle_pagine_giuste(finestra, monkeypatch):
    from windows import help_dialog
    aperti = []
    monkeypatch.setattr(help_dialog.QDesktopServices, 'openUrl', lambda url: aperti.append(url.toString()))
    for chiave in ('report', 'idea', 'voky1', 'star'):
        finestra.rows[chiave].click()
    pagina = f'https://github.com/{PROJECT_REPO}/issues'
    assert aperti == [pagina, pagina, help_dialog.ORIGINAL_URL, 'https://github.com/Rahl81/lingo#-leave-a-star']


def test_tastiera(finestra):
    d = finestra
    d.show_help()
    for chiave, riga in d.rows.items():
        solo_testo = chiave in ('rahl81', 'xtranslator', 'ai_texts')
        assert riga.focusPolicy() == (Qt.FocusPolicy.NoFocus if solo_testo else Qt.FocusPolicy.TabFocus), chiave
        assert riga.accessibleName() and riga.accessibleDescription()
    QTest.keyClick(d.rows['guide'], Qt.Key.Key_Return)
    QTest.keyClick(d.rows['log'], Qt.Key.Key_Space)
    assert d.genitore.partite == ['action_guide', 'action_export_log']
    assert not d.isModal()
    QTest.keyClick(d, Qt.Key.Key_Escape)
    assert not d.isVisible()


def test_riaperta_riparte_dalla_prima_scheda(finestra):
    finestra.show_help()
    finestra.tabs.setCurrentIndex(2)
    finestra.close()
    finestra.show_help()
    assert finestra.tabs.currentIndex() == 0


def test_novita_nella_lingua_giusta_e_senza_file(finestra, lingua, monkeypatch, tmp_path):
    assert f'Versione {APP_VERSION}' in finestra.news.toPlainText()
    lingua('fr_FR')
    finestra.retranslate()
    assert f'Version {APP_VERSION}' in finestra.news.toPlainText()
    lingua('it_IT')
    monkeypatch.chdir(tmp_path)
    finestra.retranslate()
    assert 'NEWS.md' in finestra.news.toPlainText()


def test_le_novita_partono_dalla_versione_in_corso_e_i_due_testi_vanno_insieme():
    """Chi cambia versione deve scrivere anche le novita', in italiano e in inglese."""
    def versioni(nome, parola):
        testo = open(os.path.join(ROOT, nome), encoding='utf-8').read()
        return re.findall(rf'^## {parola} (\S+) ·', testo, re.M), testo.count('\n- ')
    italiano, inglese = versioni('NOVITA.md', 'Versione'), versioni('NEWS.md', 'Version')
    assert italiano == inglese and italiano[0][0] == APP_VERSION


def test_i_file_delle_novita_entrano_nel_programma():
    build = open(os.path.join(ROOT, 'build.ps1'), encoding='utf-8').read()
    assert "'NOVITA.md'" in build and "'NEWS.md'" in build


def test_traduttori_letti_dai_file_delle_lingue(app, monkeypatch, tmp_path):
    from windows import help_dialog
    monkeypatch.chdir(ROOT)
    veri = dict(help_dialog.translators())
    assert veri['Ulrike'] == 'Deutsch' and veri['luana67'] == 'Português (Brasil)' and all(veri)
    modello = open(os.path.join(ROOT, 'prefs', 'interface', 'german.xml'), encoding='utf-8').read()
    (tmp_path / 'nuova.xml').write_text(modello.replace('Ulrike', 'Nuovo Nome'), encoding='utf-8')
    (tmp_path / 'senza.xml').write_text(modello.replace('Ulrike', ''), encoding='utf-8')
    (tmp_path / 'rotta.xml').write_text('<ts', encoding='utf-8')
    monkeypatch.setattr(help_dialog.translation_file, 'interface_dir', lambda: str(tmp_path))
    assert help_dialog.translators() == [('Nuovo Nome', 'Deutsch')]


def test_colori_leggibili_in_ogni_tema(app):
    from utils.icons import contrast
    from widgets.help_parts import HelpColors
    for palette in palettes.PALETTES.values():
        c = HelpColors(palette)
        for sfondo in (c.left, c.right, c.hover):
            assert contrast(c.text, sfondo) >= 4.5 and contrast(c.muted, sfondo) >= 4.5, palette.NAME
        assert contrast(c.bubble_text, c.bubble) >= 4.5, palette.NAME
        assert min(contrast(c.accent, c.right), contrast(c.accent, c.hover)) >= 3, palette.NAME


def test_tutti_i_testi_in_tutte_le_lingue():
    cartella = os.path.join(ROOT, 'prefs', 'interface')
    attesi = None
    for nome in sorted(os.listdir(cartella)):
        if not nome.endswith('.xml'):
            continue
        contesto = [c for c in ET.parse(os.path.join(cartella, nome)).getroot() if c.get('name') == 'HelpDialog'][0]
        testi = {s.findtext('source'): s.findtext('translation') for s in contesto}
        attesi = attesi or set(testi)
        assert set(testi) == attesi, nome
        if nome != 'english.xml':
            assert all(testi.values()), nome
        for fonte, testo in testi.items():
            assert not testo or testo.count('{}') == fonte.count('{}'), (nome, fonte)


def test_finestra_principale_apre_aiuto(app, lingua, monkeypatch):
    from singletons.state import app_state
    from storages.dictionaries import DictionariesStorage
    from storages.packages import PackagesStorage
    from windows.main_window import MainWindow
    monkeypatch.setattr(app_state, 'packages_storage', PackagesStorage(), raising=False)
    monkeypatch.setattr(app_state, 'dictionaries_storage', DictionariesStorage(), raising=False)
    w = MainWindow()
    try:
        voci = w.menu_help.actions()
        assert voci[0] is w.action_help and w.help_dialog is None
        for azione in (w.action_guide, w.action_about, w.action_about_qt, w.action_open_log_folder, w.action_privacy):
            assert azione in voci
        pulsante = [b for b, a in w.sidebar.buttons if a is w.action_help][0]
        pulsante.click()
        prima = w.help_dialog
        assert prima.isVisible()
        prima.theme = 'altro'                    # come se il tema fosse cambiato
        w.action_help.trigger()
        assert w.help_dialog is not prima and w.help_dialog.isVisible()
        w.help_dialog.close()
    finally:
        from singletons.signals import progress_signals, window_signals
        for segnale in (window_signals.message, progress_signals.initiate, progress_signals.increment,
                        progress_signals.finished):
            try:
                segnale.disconnect()
            except (RuntimeError, TypeError):
                pass
        w.deleteLater()
