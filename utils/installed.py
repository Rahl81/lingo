# -*- coding: utf-8 -*-

"""La copia installata con il file di installazione (riconoscibile da unins000.exe accanto al programma)."""

import os
import sys

from utils.constants import APP_VERSION

APP_ID = '{B7D2F0A4-6C1E-4B8E-9E57-2F6A1C4D8A31}'          # lo stesso di installer/Lingo.iss
UNINSTALL_KEY = r'Software\Microsoft\Windows\CurrentVersion\Uninstall' + '\\' + APP_ID + '_is1'


def refresh_version() -> None:
    """Dopo un aggiornamento automatico, tra le app installate di Windows deve comparire la versione nuova."""
    if sys.platform != 'win32' or not getattr(sys, 'frozen', False):
        return
    if not os.path.exists(os.path.join(os.path.dirname(sys.executable), 'unins000.exe')):
        return
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
            here = winreg.QueryValueEx(key, 'InstallLocation')[0]
            same = os.path.normcase(os.path.abspath(here)) == os.path.normcase(os.path.dirname(sys.executable))
            if same and winreg.QueryValueEx(key, 'DisplayVersion')[0] != APP_VERSION:
                winreg.SetValueEx(key, 'DisplayVersion', 0, winreg.REG_SZ, APP_VERSION)
    except OSError:
        pass
