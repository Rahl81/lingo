# -*- coding: utf-8 -*-

import logging
import os
from types import SimpleNamespace

import pytest

from utils import app_log, game_guard


@pytest.fixture
def registro(tmp_path, monkeypatch):
    """Registro vero ma dentro una cartella di prova; alla fine si staccano i gestori e si rimette tutto com'era."""
    monkeypatch.setattr(app_log, 'LOG_DIR', str(tmp_path / 'logs'))
    monkeypatch.setattr(app_log, '_setup_done', False)
    saved_hook = app_log.sys.excepthook
    before = list(app_log.log.handlers)
    app_log.setup('9.9.9')
    yield tmp_path
    for h in list(app_log.log.handlers):
        if h not in before:
            h.close()
            app_log.log.removeHandler(h)
    app_log.sys.excepthook = saved_hook


def test_il_registro_scrive_e_anonimizza(registro):
    home = os.path.expanduser('~')
    app_log.log.info('Aperto %s\\Mods\\x.package', home)
    app_log.log.info('Utente %s', os.path.basename(home))
    try:
        raise ValueError(f'errore in {home}\\file')
    except ValueError:
        app_log.log.error('Problema', exc_info=True)
    testo = open(app_log.log_path(), encoding='utf-8').read()
    assert 'Avvio Lingo - Sims 4 Translator 9.9.9' in testo
    assert home not in testo and os.path.basename(home) not in testo
    assert '~' in testo and 'ValueError' in testo


def test_export_unisce_i_file_e_mette_l_intestazione(registro):
    app_log.log.info('riga di prova')
    out = registro / 'out.txt'
    righe = app_log.export(str(out))
    testo = out.read_text(encoding='utf-8')
    assert righe >= 2 and 'riga di prova' in testo and testo.startswith('# Registro')
    assert 'Nessuna chiave API' in testo


def test_senza_setup_non_scrive_nulla(tmp_path, monkeypatch):
    monkeypatch.setattr(app_log, 'LOG_DIR', str(tmp_path / 'mai'))
    app_log.log.info('niente')
    assert not (tmp_path / 'mai').exists()


def test_cartella_non_scrivibile_non_rompe(tmp_path, monkeypatch):
    bloccata = tmp_path / 'file'
    bloccata.write_text('x')
    monkeypatch.setattr(app_log, 'LOG_DIR', str(bloccata / 'sotto'))      # una "cartella" dentro un file: impossibile
    monkeypatch.setattr(app_log, '_setup_done', False)
    app_log.setup('1')                                                    # non solleva


def test_gioco_in_esecuzione():
    elenco = '"Explorer.EXE","1234"\n"TS4_x64.exe","999","Console"\n'
    assert game_guard.game_running(lambda: elenco)
    assert not game_guard.game_running(lambda: '"Explorer.EXE","1"\n')
    assert not game_guard.game_running(lambda: (_ for _ in ()).throw(OSError('no tasklist')))


def test_file_bloccato(tmp_path):
    assert not game_guard.file_locked(str(tmp_path / 'non_esiste.package'))
    libero = tmp_path / 'a.package'
    libero.write_bytes(b'x')
    assert not game_guard.file_locked(str(libero))
    import msvcrt
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        k.CreateFileW.restype = wintypes.HANDLE
        k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                  wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        h = k.CreateFileW(str(libero), 0x80000000, 1, None, 3, 0x80, None)    # lettura, condivisa solo in lettura
        try:
            assert game_guard.file_locked(str(libero))                          # come fa il gioco
        finally:
            k.CloseHandle(h)
        assert not game_guard.file_locked(str(libero))


def finto(monkeypatch, bloccato, gioco, risposte):
    import windows.main_window as mw
    chiamate = []
    stato = {'bloccato': list(bloccato)}
    monkeypatch.setattr(mw.game_guard, 'file_locked', lambda p: stato['bloccato'].pop(0) if stato['bloccato'] else False)
    monkeypatch.setattr(mw.game_guard, 'game_running', lambda: gioco)
    monkeypatch.setattr(mw.QMessageBox, 'warning', lambda *a, **k: chiamate.append('warning') or risposte.pop(0))
    monkeypatch.setattr(mw.QMessageBox, 'question', lambda *a, **k: chiamate.append('question') or risposte.pop(0))
    monkeypatch.setattr(mw.QMessageBox, 'critical', lambda *a, **k: chiamate.append('critical'))
    return mw, chiamate


def test_file_nuovo_si_salva_senza_domande(tmp_path, monkeypatch):
    mw, chiamate = finto(monkeypatch, [], True, [])
    falso = SimpleNamespace(windowTitle=lambda: 't')
    assert mw.MainWindow.confirm_write(falso, str(tmp_path / 'nuovo.package')) is True and chiamate == []


def test_file_bloccato_si_ferma_o_riprova(tmp_path, monkeypatch):
    p = tmp_path / 'a.package'
    p.write_bytes(b'x')
    mw, chiamate = finto(monkeypatch, [True, True], False, [])
    SB = mw.QMessageBox.StandardButton
    falso = SimpleNamespace(windowTitle=lambda: 't')
    mw, chiamate = finto(monkeypatch, [True], False, [SB.Cancel])                 # annulla
    assert mw.MainWindow.confirm_write(falso, str(p)) is False and chiamate == ['warning']
    mw, chiamate = finto(monkeypatch, [True, False], False, [SB.Retry])           # riprova: ora e' libero
    assert mw.MainWindow.confirm_write(falso, str(p)) is True and chiamate == ['warning']


def test_gioco_aperto_chiede_conferma(tmp_path, monkeypatch):
    p = tmp_path / 'a.package'
    p.write_bytes(b'x')
    falso = SimpleNamespace(windowTitle=lambda: 't')
    mw, _ = finto(monkeypatch, [], True, [])
    SB = mw.QMessageBox.StandardButton
    mw, chiamate = finto(monkeypatch, [], True, [SB.No])
    assert mw.MainWindow.confirm_write(falso, str(p)) is False and chiamate == ['question']
    mw, chiamate = finto(monkeypatch, [], True, [SB.Yes])
    assert mw.MainWindow.confirm_write(falso, str(p)) is True


def test_errore_di_scrittura_messaggio_chiaro(tmp_path, monkeypatch):
    mw, chiamate = finto(monkeypatch, [], False, [])
    aggiornato = []
    falso = SimpleNamespace(windowTitle=lambda: 't', confirm_write=lambda p: True,
                            scan_dialog=SimpleNamespace(refresh_after_save=lambda: aggiornato.append(1)),
                            assistant_saved=lambda: None, first_mod_saved=lambda: None)

    def boom():
        raise PermissionError('accesso negato')
    mw.MainWindow.guarded_write(falso, str(tmp_path / 'a.package'), boom)
    assert chiamate == ['critical']                                                # niente crash, messaggio all'utente
    fatto = []
    mw.MainWindow.guarded_write(falso, str(tmp_path / 'a.package'), lambda: fatto.append(1))
    assert fatto == [1] and aggiornato == [1]          # a salvataggio riuscito l'elenco della scansione si riaggiorna
