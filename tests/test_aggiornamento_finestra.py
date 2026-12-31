# -*- coding: utf-8 -*-
"""Aggiornamento automatico nella finestra: menu, opzione, controllo all'avvio e messaggi."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from engines import updater
from singletons.config import config
from singletons.state import app_state
from storages.dictionaries import DictionariesStorage
from storages.packages import PackagesStorage
from windows import update_dialog, update_glue
from windows.main_window import MainWindow


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


SI, NO = QDialog.DialogCode.Accepted, QDialog.DialogCode.Rejected


@pytest.fixture(autouse=True)
def cartella_finta(tmp_path, monkeypatch):
    # le prove non scrivono nelle impostazioni vere
    monkeypatch.setattr(update_glue, 'CACHE', str(tmp_path / 'update_release.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    vecchio = config.value('update', 'popup')
    config.set_value('update', 'popup', True)
    yield
    config.set_value('update', 'popup', vecchio)


@pytest.fixture
def finestra(app):
    import shiboken6
    app_state.set_packages_storage(PackagesStorage())
    app_state.set_dictionaries_storage(DictionariesStorage())
    app_state.dictionaries_storage.loaded = True
    vecchi = (config.value('update', 'check'), config.value('update', 'last'))
    w = MainWindow()
    yield w
    config.set_value('update', 'check', vecchi[0])
    config.set_value('update', 'last', vecchi[1])
    w.hide()
    shiboken6.delete(w)
    app_state.set_current_package(None)
    app_state.set_current_instance(0)


PAGINA = 'https://github.com/Rahl81/lingo/releases/tag/v9.0.0'


def release():
    return updater.Release('9.0.0', 'v9.0.0', 'Novita', 'https://x', 'Lingo-9.0.0-windows.zip', 1, 'ab', PAGINA)


def test_voce_di_menu_e_opzione(finestra):
    assert finestra.action_check_updates in finestra.menu_help.actions()
    assert finestra.action_check_updates.text()
    assert config.value('update', 'check') is True or config.value('update', 'check') is False


def test_avvio_non_controlla_da_codice_sorgente_ne_se_disattivato_ne_se_gia_fatto_oggi(finestra, monkeypatch):
    chiamate = []
    monkeypatch.setattr(update_glue.QTimer, 'singleShot', lambda ms, f: chiamate.append(ms))
    monkeypatch.setattr(updater, 'can_apply', lambda: False)
    finestra.update_start()
    assert chiamate == []                                        # non e' l'exe
    monkeypatch.setattr(updater, 'can_apply', lambda: True)
    config.set_value('update', 'check', False)
    finestra.update_start()
    assert chiamate == []                                        # disattivato dall'utente
    config.set_value('update', 'check', True)
    config.set_value('update', 'last', update_glue.date.today().isoformat())
    finestra.update_start()
    assert chiamate == []                                        # gia' controllato oggi
    config.set_value('update', 'last', '2000-01-01')
    finestra.update_start()
    assert chiamate == [4000]


def test_nessun_messaggio_in_silenzio_e_messaggio_su_richiesta(finestra, monkeypatch):
    mostrati = []
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: mostrati.append('info'))
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: mostrati.append('warn'))
    for stato in (updater.CURRENT, updater.ERROR):
        finestra.update_on_result(updater.CheckResult(stato), True)
    assert mostrati == []
    finestra.update_on_result(updater.CheckResult(updater.CURRENT, message='v1'), False)
    finestra.update_on_result(updater.CheckResult(updater.ERROR, message='rete'), False)
    assert mostrati == ['info', 'warn']


def test_controllo_riuscito_segna_la_data_ma_un_errore_no(finestra, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: None)
    config.set_value('update', 'last', '')
    finestra.update_on_result(updater.CheckResult(updater.ERROR), True)
    assert config.value('update', 'last') == ''
    finestra.update_on_result(updater.CheckResult(updater.CURRENT), True)
    assert config.value('update', 'last') == update_glue.date.today().isoformat()


def test_da_codice_sorgente_propone_la_pagina_e_non_scarica(finestra, monkeypatch):
    aperti, scaricati = [], []
    monkeypatch.setattr(updater, 'can_apply', lambda: False)
    monkeypatch.setattr(update_dialog.UpdateDialog, 'exec', lambda self: SI)
    monkeypatch.setattr(update_glue.QDesktopServices, 'openUrl', lambda url: aperti.append(url.toString()))
    monkeypatch.setattr(finestra, 'update_download', lambda r: scaricati.append(r))
    finestra.update_offer(release())
    assert aperti == [PAGINA] and scaricati == []


def test_se_l_utente_dice_no_non_si_scarica_niente(finestra, monkeypatch):
    scaricati = []
    monkeypatch.setattr(updater, 'can_apply', lambda: True)
    monkeypatch.setattr(update_dialog.UpdateDialog, 'exec', lambda self: NO)
    monkeypatch.setattr(finestra, 'update_download', lambda r: scaricati.append(r))
    finestra.update_offer(release())
    assert scaricati == []
    monkeypatch.setattr(update_dialog.UpdateDialog, 'exec', lambda self: SI)
    finestra.update_offer(release())
    assert len(scaricati) == 1


def test_scarico_fallito_avvisa_e_non_avvia_nulla(finestra, monkeypatch):
    avvisi, partiti = [], []

    class Finto:
        def close(self):
            pass

    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: avvisi.append(1))
    monkeypatch.setattr(updater, 'launch', lambda *a, **k: partiti.append(1))
    finestra.update_downloaded(Finto(), release(), '', 'checksum mismatch')
    assert avvisi == [1] and partiti == []
    finestra.update_downloaded(Finto(), release(), '', 'stopped')          # annullato dall'utente: nessun avviso
    assert avvisi == [1]


def test_pulsante_in_barra_sotto_opzioni_si_colora_quando_c_e_una_versione_nuova(finestra, monkeypatch):
    azioni = [a for _b, a in finestra.sidebar.buttons]
    assert azioni[-4:] == [finestra.action_options, finestra.action_check_updates, finestra.action_donate, finestra.action_help]
    vecchia = config.value('update', 'available')
    try:
        monkeypatch.setattr(finestra, 'update_offer', lambda r: None)
        assert not finestra.sidebar.alerted(finestra.action_check_updates)
        finestra.update_on_result(updater.CheckResult(updater.NEWER, release()), True)
        pulsante = [b for b, a in finestra.sidebar.buttons if a is finestra.action_check_updates][0]
        assert finestra.sidebar.alerted(finestra.action_check_updates)
        assert '9.0.0' in pulsante.toolTip() and 'background' in pulsante.styleSheet()
        finestra.sidebar.set_wide(True)
        assert 'background' in pulsante.styleSheet()                 # resta colorato anche allargando la barra
        finestra.sidebar.set_wide(False)
        finestra.update_on_result(updater.CheckResult(updater.CURRENT), True)
        assert not finestra.sidebar.alerted(finestra.action_check_updates) and 'background' not in pulsante.styleSheet()
    finally:
        config.set_value('update', 'available', vecchia)


def test_il_colore_resta_al_riavvio_finche_non_si_aggiorna(finestra):
    vecchia = config.value('update', 'available')
    try:
        config.set_value('update', 'available', '99.0')
        finestra.update_retranslate()
        assert finestra.sidebar.alerted(finestra.action_check_updates)
        config.set_value('update', 'available', '1.0')               # gia' installata o superata
        finestra.update_retranslate()
        assert not finestra.sidebar.alerted(finestra.action_check_updates)
    finally:
        config.set_value('update', 'available', vecchia)


def test_finestra_versioni_dimensione_e_novita_formattate(finestra):
    r = updater.Release('9.0.0', 'v9.0.0', '## Novita\n\n- **Prima** cosa', 'https://x', 'a.zip', 190 * 1024 * 1024, 'ab')
    d = update_dialog.UpdateDialog(r, True, True)
    assert [v.text() for v in d.values][1] == '9.0.0'
    assert d.values[2].text().startswith('190') and d.values[2].text().endswith('MB')
    testo = d.notes.toPlainText()
    assert 'Prima cosa' in testo and '**' not in testo and '##' not in testo
    assert not d.cb_hide.isChecked()


def test_pagina_fuori_dal_progetto_non_si_apre():
    r = release()
    r.page = 'https://altrosito.example/x'
    assert update_dialog.page_url(r) == updater.RELEASES_PAGE


def test_non_mostrare_piu_all_avvio_ma_dal_pulsante_si(finestra, monkeypatch):
    aperte = []

    def chiudi_spuntando(self):
        aperte.append(1)
        self.cb_hide.setChecked(True)
        return NO

    monkeypatch.setattr(update_dialog.UpdateDialog, 'exec', chiudi_spuntando)
    finestra.update_on_result(updater.CheckResult(updater.NEWER, release()), True)
    assert aperte == [1] and config.value('update', 'popup') is False
    finestra.update_on_result(updater.CheckResult(updater.NEWER, release()), True)      # all'avvio: niente finestra
    assert aperte == [1]
    finestra.update_clicked()                                                           # su richiesta: si'
    assert aperte == [1, 1]


def test_riavvio_lo_stesso_giorno_ripropone_senza_chiedere_a_github(finestra, monkeypatch):
    update_glue.save_release(release())
    proposte, controlli = [], []
    monkeypatch.setattr(updater, 'can_apply', lambda: True)
    monkeypatch.setattr(update_glue.QTimer, 'singleShot', lambda ms, f: f())
    monkeypatch.setattr(finestra, 'update_offer', lambda r: proposte.append(r.version))
    monkeypatch.setattr(finestra, 'update_run_check', lambda s: controlli.append(1))
    config.set_value('update', 'check', True)
    config.set_value('update', 'last', update_glue.date.today().isoformat())
    finestra.update_start()
    assert proposte == ['9.0.0'] and controlli == []
    update_glue.save_release(None)
    finestra.update_start()
    assert proposte == ['9.0.0']
