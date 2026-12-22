# -*- coding: utf-8 -*-

import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUIDA = os.path.join(ROOT, 'GUIDA.md')


@pytest.fixture(scope='module')
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def etichette_italiane():
    xml = open(os.path.join(ROOT, 'prefs', 'interface', 'italian.xml'), encoding='utf-8').read()
    return set(re.findall(r'<translation>(.*?)</translation>', xml, re.S))


def test_la_guida_esiste_e_non_e_vuota():
    from windows.guide_dialog import read_guide
    testo = read_guide(GUIDA)
    assert testo and len(testo) > 3000 and testo.startswith('# Guida')


def test_file_mancante_o_vuoto(tmp_path):
    from windows.guide_dialog import read_guide
    assert read_guide(str(tmp_path / 'non_c_e.md')) is None
    vuoto = tmp_path / 'v.md'
    vuoto.write_text('  \n', encoding='utf-8')
    assert read_guide(str(vuoto)) is None


def test_le_voci_di_menu_citate_nella_guida_esistono_nel_programma():
    """Ogni «Menu > Voce» della guida deve corrispondere a etichette vere dell'interfaccia italiana."""
    etichette = etichette_italiane()
    citazioni = re.findall(r'\*\*([^*\n]+? > [^*\n]+?)\*\*', open(GUIDA, encoding='utf-8').read())
    assert len(citazioni) >= 8
    for cit in citazioni:
        for parte in cit.split(' > '):
            parte = parte.strip()
            assert parte in etichette or parte.rstrip('.') in etichette or parte + '...' in etichette, \
                f'«{parte}» (da «{cit}») non è un\'etichetta del programma'


def test_pulsanti_e_scelte_citati_nella_guida_esistono():
    etichette = etichette_italiane()
    for voce in ('Solo le stringhe non tradotte', 'Tutto', 'Solo Selezione', 'Record Esportati', 'Costruisci Dizionari',
                 "Aggiorna l'elenco dei pacchetti dal gioco", 'Percorso del Gioco', 'Finalizza il package',
                 'Traduci dai Dizionari', 'Controlla traduzioni', 'Importa'):
        assert voce in etichette, voce


def test_la_finestra_mostra_la_guida(qapp, monkeypatch):
    from windows.guide_dialog import GuideDialog
    d = GuideDialog(path=GUIDA)
    monkeypatch.setattr(GuideDialog, 'exec', lambda self: 0)
    d.show_guide()
    testo = d.browser.toPlainText()
    assert 'Esportare solo le righe non tradotte' in testo and 'Il gioco non carica la traduzione' in testo


def test_la_finestra_con_guida_mancante_avvisa(qapp, monkeypatch, tmp_path):
    from windows.guide_dialog import GuideDialog
    d = GuideDialog(path=str(tmp_path / 'no.md'))
    monkeypatch.setattr(GuideDialog, 'exec', lambda self: 0)
    d.show_guide()
    assert 'no.md' in d.browser.toPlainText()


def test_build_porta_la_guida_nel_pacchetto():
    assert "'GUIDA.md'" in open(os.path.join(ROOT, 'build.ps1'), encoding='utf-8').read()


def test_la_finestra_principale_si_costruisce_e_ha_la_voce_guida(qapp, monkeypatch):
    """Costruisce davvero la finestra principale: un collegamento sbagliato farebbe fallire l'avvio."""
    from singletons.state import app_state
    from storages.dictionaries import DictionariesStorage
    from storages.packages import PackagesStorage
    from windows.main_window import MainWindow
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(app_state, 'packages_storage', PackagesStorage(), raising=False)
    monkeypatch.setattr(app_state, 'dictionaries_storage', DictionariesStorage(), raising=False)
    w = MainWindow()
    try:
        assert w.action_guide.text() and w.action_guide in w.menu_help.actions()
        assert w.guide_dialog is not None and w.action_guide.shortcut().toString() == 'F1'
    finally:
        # la finestra resta collegata ai segnali globali (message apre una finestra modale): va staccata,
        # altrimenti un test successivo che emette un messaggio si blocca
        from singletons.signals import progress_signals, window_signals
        for segnale in (window_signals.message, progress_signals.initiate, progress_signals.increment,
                        progress_signals.finished):
            try:
                segnale.disconnect()
            except (RuntimeError, TypeError):
                pass
        w.deleteLater()


def test_finestra_informazioni(qapp):
    from windows.about_dialog import AboutDialog, about_html
    from utils.constants import APP_VERSION
    html = about_html()
    assert APP_VERSION in html and 'voky1' in html and 'MIT' in html and 'Electronic Arts' in html
    d = AboutDialog()
    assert APP_VERSION in d.label.text() and d.btn_qt.text() and d.btn_ok.text()
