""""Apri con Lingo": la voce di Windows, i file passati alla finestra gia' aperta, il lavoro non salvato."""

import os
import subprocess
import sys
import time
import uuid

import pytest
from PySide6.QtWidgets import QApplication

from utils import shell_menu, single_window

windows_only = pytest.mark.skipif(os.name != 'nt', reason='solo Windows')


@pytest.fixture(scope='module')
def qapp():
    return QApplication.instance() or QApplication([])


@windows_only
def test_voce_di_windows_si_mette_e_si_toglie():
    import winreg
    root = rf'Software\LingoProva\{uuid.uuid4().hex}'
    exe = r'C:\Cartella con spazi e àccenti\Lingo.exe'
    try:
        assert not shell_menu.is_registered(exe, root)
        shell_menu.register(exe, 'Apri con Lingo', root)
        assert shell_menu.is_registered(exe, root)
        assert not shell_menu.is_registered(r'C:\Altra\Lingo.exe', root)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, shell_menu.key_path('.package', root)) as key:
            assert winreg.QueryValueEx(key, '')[0] == 'Apri con Lingo'
            assert winreg.QueryValueEx(key, 'Icon')[0] == f'"{exe}",0'
            winreg.QueryValueEx(key, 'NeverDefault')
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, shell_menu.key_path('.stbl', root) + r'\command') as key:
            assert winreg.QueryValueEx(key, '')[0] == f'"{exe}" "%1"'
        shell_menu.unregister(root)
        assert not shell_menu.is_registered(exe, root)
    finally:
        shell_menu.unregister(root)
        for extension in shell_menu.EXTENSIONS:
            for path in (rf'{root}\{extension}\shell', rf'{root}\{extension}'):
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
                except OSError:
                    pass
        for path in (root, r'Software\LingoProva'):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
            except OSError:
                pass


def test_fuori_dal_programma_compilato_non_si_collega_niente():
    assert shell_menu.program() == ''


def test_dagli_argomenti_si_prendono_solo_i_file_che_lingo_apre(tmp_path):
    good = tmp_path / 'Un mod è qui.package'
    good.write_bytes(b'x')
    other = tmp_path / 'foto.png'
    other.write_bytes(b'x')
    assert single_window.files_from(['-style', 'windows', str(good), str(other), str(tmp_path / 'manca.package')]) == [str(good)]


def test_ogni_copia_ha_il_suo_canale():
    assert single_window.channel(r'C:\a\Lingo.exe') != single_window.channel(r'C:\b\Lingo.exe')


def pump(qapp, condition, seconds=15.0):
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        qapp.processEvents()
        time.sleep(0.02)


@windows_only
def test_un_secondo_lingo_passa_i_file_al_primo(qapp, tmp_path):
    name = 'lingo-prova-' + uuid.uuid4().hex
    assert single_window.is_first(name)
    files = []
    for n in ('uno è.package', 'due con spazi.package'):
        (tmp_path / n).write_bytes(b'x')
        files.append(str(tmp_path / n))
    got, busy = [], [True]

    def open_files(paths):
        if busy.pop() if busy else False:
            return False                      # una finestra di dialogo e' aperta: si riprova
        got.append(sorted(paths))
        return True

    receiver = single_window.Receiver(name)
    receiver.ready(open_files)
    code = ('import sys; from PySide6.QtWidgets import QApplication; from utils import single_window as s;'
            'app = QApplication([]); sys.exit(0 if not s.is_first(sys.argv[1]) and s.send(sys.argv[1], [sys.argv[2]]) else 1)')
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
    others = [subprocess.Popen([sys.executable, '-c', code, name, f], env=env) for f in files]
    pump(qapp, lambda: all(p.poll() is not None for p in others) and bool(got))
    assert [p.returncode for p in others] == [0, 0]
    assert got == [sorted(files)]             # una sola apertura, con tutti i file


def test_con_lavoro_non_salvato_si_chiede_prima(monkeypatch):
    from windows.main_window import MainWindow
    calls = []

    class Window:
        def isVisible(self):
            return True

        def isMinimized(self):
            return False

        def raise_(self):
            pass

        def activateWindow(self):
            pass

        def check_modified(self, multi):
            calls.append('chiede')
            return answer[0]

        def load(self, files):
            calls.append(files)

    monkeypatch.setattr(QApplication, 'activeModalWidget', staticmethod(lambda: None))
    answer = [False]                          # "Annulla": non si tocca niente
    assert MainWindow.open_from_windows(Window(), ['a.package']) is True
    assert calls == ['chiede']
    answer[0] = True
    assert MainWindow.open_from_windows(Window(), ['a.package']) is True
    assert calls == ['chiede', 'chiede', ['a.package']]
    monkeypatch.setattr(QApplication, 'activeModalWidget', staticmethod(lambda: object()))
    assert MainWindow.open_from_windows(Window(), ['a.package']) is False
