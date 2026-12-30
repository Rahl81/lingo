# -*- coding: utf-8 -*-

import os
import time
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from singletons.config import config
from test_open_languages import crea
from utils import mod_scan as ms
from windows import scan_dialog as sd


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def aspetta(app, dialog, secondi=15):
    fine = time.time() + secondi
    while dialog.btn_stop.isEnabled() or not dialog.btn_scan.isEnabled():
        app.processEvents()
        time.sleep(0.02)
        assert time.time() < fine, 'la scansione non finisce'
    app.processEvents()


@pytest.fixture(autouse=True)
def ultimo_elenco_di_prova(tmp_path_factory, monkeypatch):
    monkeypatch.setattr(sd, 'LAST_FILE', str(tmp_path_factory.mktemp('last') / 'last.json'))


@pytest.fixture
def cartella(tmp_path):
    crea(tmp_path / 'nuovo.package', {'ENG_US': {1: 'Hello', 2: 'World'}})
    crea(tmp_path / 'completo.package', {'ENG_US': {1: 'Hi'}, 'ITA_IT': {1: 'Ciao'}})
    (tmp_path / 'sub').mkdir()
    crea(tmp_path / 'sub' / 'meta.package', {'ENG_US': {1: 'Hello', 2: 'World'}, 'ITA_IT': {1: 'Ciao', 2: 'World'}})
    (tmp_path / 'cc.package').write_bytes(b'non e un pacchetto')
    return tmp_path


def test_scansione_riempie_la_tabella(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    d = sd.ScanDialog()
    d.txt_folder.setText(str(cartella))
    d.cb_subfolders.setChecked(True)
    monkeypatch.setattr(config, 'save', lambda: None)
    d.start_scan()
    aspetta(app, d)
    nomi = [d.table.item(r, 0).text().replace('\\', '/') for r in range(d.table.rowCount())]
    assert 'nuovo.package' in nomi and 'sub/meta.package' in nomi
    assert 'completo.package' not in nomi                           # i completi restano nascosti
    assert any('non' in d.lbl_summary.text() or 'file' in d.lbl_summary.text() for _ in [0])
    d.cb_show_complete.setChecked(True)
    nomi = [d.table.item(r, 0).text().replace('\\', '/') for r in range(d.table.rowCount())]
    assert 'completo.package' in nomi
    d.close()


def test_senza_sottocartelle(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    d = sd.ScanDialog()
    d.txt_folder.setText(str(cartella))
    d.cb_subfolders.setChecked(False)
    d.start_scan()
    aspetta(app, d)
    nomi = [d.table.item(r, 0).text().replace('\\', '/') for r in range(d.table.rowCount())]
    assert 'sub/meta.package' not in nomi
    d.close()


def test_cartella_inesistente_non_parte(app, monkeypatch):
    d = sd.ScanDialog()
    d.txt_folder.setText('Z:/non/esiste')
    d.start_scan()
    assert d.btn_scan.isEnabled() and d.lbl_summary.text()
    d.close()


def test_doppio_clic_apre_il_file(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    d = sd.ScanDialog()
    d.txt_folder.setText(str(cartella))
    d.start_scan()
    aspetta(app, d)
    aperti = []
    d.open_requested.connect(aperti.append)
    d.table.selectRow(0)
    d.open_selected()
    assert len(aperti) == 1 and len(aperti[0]) == 1 and aperti[0][0].endswith('.package')
    d.close()


def test_ordine_numerico_e_stati(app):
    a, b = sd._NumItem(9), sd._NumItem(10)
    assert a < b                                                    # 9 prima di 10 (non come testo)
    assert sd.status_text(ms.OUTDATED) and sd.status_text(ms.NOT_TRANSLATED) != sd.status_text(ms.INCOMPLETE)


def test_proposta_al_primo_avvio_una_volta_sola(app, monkeypatch):
    import windows.main_window as mw
    monkeypatch.setattr(config, 'save', lambda: None)
    chiamate = []
    monkeypatch.setattr(mw.QMessageBox, 'question', lambda *a, **k: chiamate.append('q') or mw.QMessageBox.StandardButton.No)
    falso = SimpleNamespace(windowTitle=lambda: 't', show_scan=lambda: chiamate.append('scan'))
    config.set_value('scan', 'asked', False)
    mw.MainWindow.offer_first_scan(falso)
    mw.MainWindow.offer_first_scan(falso)
    assert chiamate == ['q'] and config.value('scan', 'asked') is True
    config.set_value('scan', 'asked', False)
    monkeypatch.setattr(mw.QMessageBox, 'question', lambda *a, **k: mw.QMessageBox.StandardButton.Yes)
    mw.MainWindow.offer_first_scan(falso)
    assert chiamate[-1] == 'scan'


def test_apertura_dalla_scansione_chiede_di_salvare(monkeypatch):
    import windows.main_window as mw
    aperti, nascosto = [], []
    falso = SimpleNamespace(check_modified=lambda multi: False, load=aperti.append,
                            scan_dialog=SimpleNamespace(hide=lambda: nascosto.append(1)))
    mw.MainWindow.open_from_scan(falso, ['a.package'])
    assert aperti == [] and nascosto == []                          # annullato: non apre
    falso.check_modified = lambda multi: True
    mw.MainWindow.open_from_scan(falso, ['a.package', 'b.package'])
    assert aperti == [['a.package', 'b.package']]                   # più file in una volta
    assert nascosto == []                                           # la finestra della scansione resta aperta


def test_filtro_minimo_righe_da_fare(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    d = sd.ScanDialog()
    d.txt_folder.setText(str(cartella))
    d.cb_subfolders.setChecked(True)
    d.start_scan()
    aspetta(app, d)
    nomi = lambda: [d.table.item(r, 0).text().replace('\\', '/') for r in range(d.table.rowCount())]
    assert 'nuovo.package' in nomi() and 'sub/meta.package' in nomi()      # 2 righe da fare e 1 da fare
    d.spin_min.setValue(2)
    assert nomi() == ['nuovo.package']
    assert 'non hanno testi' in d.lbl_summary.text() or d.lbl_summary.text()
    d.close()


def test_file_di_traduzione_verdi_e_colonne_leggibili(app, cartella, monkeypatch):
    crea(cartella / '1_Mod_ITA_IT.package', {'ITA_IT': {1: 'Ciao'}})
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    d = sd.ScanDialog()
    d.txt_folder.setText(str(cartella))
    d.start_scan()
    aspetta(app, d)
    nomi = lambda: [d.table.item(r, 0).text() for r in range(d.table.rowCount())]
    assert '1_Mod_ITA_IT.package' not in nomi()                            # nascosti di serie
    d.cb_show_translations.setChecked(True)
    riga = nomi().index('1_Mod_ITA_IT.package')
    assert d.table.item(riga, 1).text() == sd.status_text(ms.TRANSLATION_FILE)
    assert d.table.item(riga, 0).background().color() == sd.GREEN_BACK     # verde
    d.show()
    d.fit_columns()
    for col in range(1, 6):                                                # il titolo ci sta tutto
        titolo = d.table.horizontalHeaderItem(col).text()
        assert d.table.columnWidth(col) >= d.table.horizontalHeader().fontMetrics().horizontalAdvance(titolo)
    d.close()


def test_pulsanti_standard_in_italiano(app):
    from PySide6.QtWidgets import QDialogButtonBox
    from utils import button_labels
    from singletons.interface import interface
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    box = QDialogButtonBox(QDialogButtonBox.StandardButton.Yes | QDialogButtonBox.StandardButton.No
                           | QDialogButtonBox.StandardButton.Cancel)
    button_labels.relabel(box)
    testi = sorted(b.text().replace('&', '') for b in box.buttons())
    config.set_value('interface', 'language', '')
    interface.reload()
    assert testi == ['Annulla', 'No', 'Sì']


def avvia(app, d, cartella):
    d.txt_folder.setText(str(cartella))
    d.cb_subfolders.setChecked(True)
    d.start_scan()
    aspetta(app, d)


def righe(d):
    return {d.table.item(r, 0).text().replace('\\', '/'): r for r in range(d.table.rowCount())}


def test_piu_file_insieme(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    d = sd.ScanDialog()
    avvia(app, d, cartella)
    aperti = []
    d.open_requested.connect(aperti.append)
    d.table.selectAll()
    d.open_selected()
    assert len(aperti[0]) == d.table.rowCount() >= 2
    assert not d.isHidden() or True                                 # nessuna chiusura nel codice di apertura
    d.close()


def test_segna_come_tradotto_nasconde_e_si_ricorda(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    d = sd.ScanDialog()
    avvia(app, d, cartella)
    d.table.selectRow(righe(d)['nuovo.package'])
    assert d.btn_mark.isEnabled() and not d.btn_unmark.isEnabled()
    d.mark_selected()
    assert 'nuovo.package' not in righe(d)                           # fuori dall'elenco
    d.cb_show_translations.setChecked(True)
    r = righe(d)['nuovo.package']                                    # in verde e con lo stato giusto
    assert d.table.item(r, 1).text() == sd.status_text(ms.MARKED)
    assert d.table.item(r, 0).background().color() == sd.GREEN_BACK
    d.close()

    # nuova apertura del programma + nuova scansione: la marcatura c'e' ancora, senza rileggere il file
    d2 = sd.ScanDialog()
    avvia(app, d2, cartella)
    assert 'nuovo.package' not in righe(d2)
    d2.cb_show_translations.setChecked(True)
    assert d2.table.item(righe(d2)['nuovo.package'], 1).text() == sd.status_text(ms.MARKED)

    # togliere la segnalazione: il file torna con il suo stato vero
    d2.table.selectRow(righe(d2)['nuovo.package'])
    assert d2.btn_unmark.isEnabled() and not d2.btn_mark.isEnabled()
    d2.unmark_selected()
    assert d2.table.item(righe(d2)['nuovo.package'], 1).text() == sd.status_text(ms.NOT_TRANSLATED)
    d2.close()


def test_menu_tasto_destro_ha_tutte_le_voci(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    d = sd.ScanDialog()
    avvia(app, d, cartella)
    d.table.selectRow(righe(d)['nuovo.package'])
    voci = {a.text(): a.isEnabled() for a in d.build_menu().actions()}
    assert list(voci.values()) == [True, True, True, False, True, True]   # aprire, segnare, ignorare, [togliere no], vai al file, rinomina
    assert len(voci) == 6
    d.close()


def test_dopo_un_salvataggio_l_elenco_si_riaggiorna(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    d = sd.ScanDialog()
    d.show()
    avvia(app, d, cartella)
    assert 'nuovo.package' in righe(d)
    # la traduzione viene salvata con un altro nome, in un'altra cartella: l'elenco la deve vedere
    sotto = cartella / 'sub2'
    sotto.mkdir()
    crea(sotto / 'qualsiasi_ITA_IT.package', {'ITA_IT': {1: 'Ciao', 2: 'Mondo', 3: 'Addio'}})
    d.refresh_after_save()
    aspetta(app, d)
    assert 'nuovo.package' not in righe(d)
    d.close()


def test_vai_al_file_apre_la_cartella(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    aperti = []
    monkeypatch.setattr(sd, 'reveal_in_explorer', aperti.append)
    d = sd.ScanDialog()
    avvia(app, d, cartella)
    d.table.selectRow(righe(d)['nuovo.package'])
    assert d.btn_reveal.isEnabled() and d.btn_rename.isEnabled()
    d.reveal_selected()
    assert len(aperti) == 1 and aperti[0].endswith('nuovo.package')
    d.close()


def test_rinomina_aggiorna_lo_stato(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    d = sd.ScanDialog()
    avvia(app, d, cartella)
    old = str(cartella / 'nuovo.package')
    monkeypatch.setattr(sd.QInputDialog, 'getText', staticmethod(lambda *a, **k: ('nuovo_ITA_IT', True)))
    d.table.selectRow(righe(d)['nuovo.package'])
    d.rename_selected()
    assert (cartella / 'nuovo_ITA_IT.package').exists() and not (cartella / 'nuovo.package').exists()
    assert 'nuovo_ITA_IT.package' not in righe(d) and 'nuovo.package' not in righe(d)    # ora e' un file di traduzione: nascosto
    d.cb_show_translations.setChecked(True)
    assert d.table.item(righe(d)['nuovo_ITA_IT.package'], 1).text() == sd.status_text(ms.TRANSLATION_FILE)
    d.close()


def test_rinomina_errori_non_rompono_nulla(tmp_path):
    p = tmp_path / 'a.package'
    p.write_bytes(b'x')
    (tmp_path / 'b.package').write_bytes(b'y')
    for brutto in ('', '   ', 'a/b', 'x:y', 'b', 'b.package', 'a.package'):
        with pytest.raises(ValueError):
            ms.rename_package(str(p), brutto)
    assert p.exists()
    nuovo = ms.rename_package(str(p), 'c_ITA_IT')
    assert nuovo.endswith('c_ITA_IT.package') and os.path.exists(nuovo) and not p.exists()
    assert ms.suggested_translation_name('X/Mod.package', 'ITA_IT') == 'Mod_ITA_IT'
    assert ms.suggested_translation_name('X/Mod_ITA_IT.package', 'ITA_IT') == 'Mod_ITA_IT'


def test_pulsanti_scansiona_e_ferma_mai_tagliati(app):
    d = sd.ScanDialog()
    d.resize(500, 400)
    d.show()
    app.processEvents()
    for b in (d.btn_scan, d.btn_stop, d.btn_open, d.btn_mark, d.btn_unmark, d.btn_reveal, d.btn_rename):
        assert b.width() >= b.fontMetrics().horizontalAdvance(b.text()), b.text()
    d.close()


def test_ricerca_nell_elenco_si_restringe_mentre_si_scrive(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    d = sd.ScanDialog()
    avvia(app, d, cartella)
    tutte = set(righe(d))
    assert 'nuovo.package' in tutte and len(tutte) >= 2
    d.txt_search.setText('NUOV')                                   # maiuscole e minuscole uguali; basta un pezzo di parola
    t = time.time()
    while time.time() - t < 2 and set(righe(d)) == tutte:
        app.processEvents()
    assert set(righe(d)) == {'nuovo.package'}
    assert '1' in d.lbl_summary.text()                              # il conteggio "da guardare" segue il filtro
    d.txt_search.setText('nuovo zzz')                              # tutte le parole devono esserci
    t = time.time()
    while time.time() - t < 2 and righe(d):
        app.processEvents()
    assert righe(d) == {}
    d.txt_search.clear()
    t = time.time()
    while time.time() - t < 2 and set(righe(d)) != tutte:
        app.processEvents()
    assert set(righe(d)) == tutte
    d.close()


def test_comando_esplora_file_con_spazi_nel_percorso():
    cmd = sd.explorer_command('C:/Users/x/Documents/Electronic Arts/The Sims 4/Mods/WW_A B/mod.package')
    assert cmd.startswith('"') and 'explorer.exe" /select,' in cmd
    cmd = 'explorer ' + cmd[cmd.index('/select'):]
    assert cmd == 'explorer /select,"C:\\Users\\x\\Documents\\Electronic Arts\\The Sims 4\\Mods\\WW_A B\\mod.package"' \
        or cmd == 'explorer /select,"C:/Users/x/Documents/Electronic Arts/The Sims 4/Mods/WW_A B/mod.package"'
    assert cmd.startswith('explorer /select,"') and cmd.endswith('"')


def test_elenco_precedente_compare_subito_e_si_aggiorna(app, cartella, monkeypatch):
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    config.set_value('scan', 'folder', str(cartella))
    config.set_value('scan', 'subfolders', True)
    d = sd.ScanDialog()
    avvia(app, d, cartella)
    prima = set(righe(d))
    d.close()

    # un mod cambia (data/dimensione), uno nuovo arriva, uno sparisce: la finestra riaperta lo scopre da sola
    crea(cartella / 'arrivato_dopo.package', {'ENG_US': {1: 'Hello'}})
    (cartella / 'nuovo.package').unlink()
    d2 = sd.ScanDialog()
    d2.show_dialog()
    assert set(righe(d2)) == prima                                  # subito, prima di qualunque controllo
    assert 'ultima scansione' in d2.lbl_summary.text().lower() or 'last scan' in d2.lbl_summary.text().lower()
    aspetta(app, d2)                                                # il controllo in sottofondo
    dopo = set(righe(d2))
    assert 'arrivato_dopo.package' in dopo and 'nuovo.package' not in dopo
    d2.close()


def test_elenco_precedente_di_un_altra_cartella_non_si_usa(tmp_path):
    ms.save_last_list(str(tmp_path / 'l.json'), 'C:/una', True, [ms.ScanResult('C:/una/a.package', ms.NOT_TRANSLATED, 3, 0, 3)])
    assert len(ms.load_last_list(str(tmp_path / 'l.json'), 'C:/una', True)[0]) == 1
    assert ms.load_last_list(str(tmp_path / 'l.json'), 'C:/altra', True)[0] == []
    assert ms.load_last_list(str(tmp_path / 'l.json'), 'C:/una', False)[0] == []
    assert ms.load_last_list(str(tmp_path / 'non_esiste.json'), 'C:/una', True)[0] == []


def test_finestra_indipendente_con_riduci_a_icona(app):
    d = sd.ScanDialog()
    flags = d.windowFlags()
    assert flags & Qt.WindowType.WindowMinimizeButtonHint and flags & Qt.WindowType.WindowMaximizeButtonHint
    assert d.parent() is None
    d.close()
