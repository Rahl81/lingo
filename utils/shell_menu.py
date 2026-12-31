# -*- coding: utf-8 -*-
"""La voce "Apri con Lingo" nel menu del tasto destro di Windows, sui file dei mod.

Solo per l'utente (HKEY_CURRENT_USER), senza permessi di amministratore. Sta in SystemFileAssociations: si aggiunge al
menu senza cambiare il programma del doppio clic (per esempio Sims 4 Studio). Le stesse chiavi le scrive e le toglie
l'installatore (installer/Lingo.iss)."""

import os
import sys

try:
    import winreg
except ImportError:          # non siamo su Windows
    winreg = None

EXTENSIONS = ('.package', '.stbl')
ROOT = r'Software\Classes\SystemFileAssociations'


def key_path(extension: str, root: str = ROOT) -> str:
    return f'{root}\\{extension}\\shell\\Lingo'


def program() -> str:
    """L'.exe da mettere nel menu ('' se Lingo non e' compilato: non c'e' niente da collegare)."""
    return os.path.abspath(sys.executable) if winreg and getattr(sys, 'frozen', False) else ''


def command(exe: str) -> str:
    return f'"{exe}" "%1"'


def _read(path: str) -> str:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            return str(winreg.QueryValueEx(key, '')[0])
    except OSError:
        return ''


def is_registered(exe: str, root: str = ROOT) -> bool:
    """La voce c'e' e apre proprio questo programma."""
    return bool(exe) and _read(key_path(EXTENSIONS[0], root) + r'\command').lower() == command(exe).lower()


def register(exe: str, label: str, root: str = ROOT) -> None:
    for extension in EXTENSIONS:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path(extension, root)) as key:
            winreg.SetValueEx(key, '', 0, winreg.REG_SZ, label)
            winreg.SetValueEx(key, 'Icon', 0, winreg.REG_SZ, f'"{exe}",0')
            winreg.SetValueEx(key, 'MultiSelectModel', 0, winreg.REG_SZ, 'Player')     # anche con molti file scelti
            winreg.SetValueEx(key, 'NeverDefault', 0, winreg.REG_SZ, '')              # mai al posto del doppio clic
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path(extension, root) + r'\command') as key:
            winreg.SetValueEx(key, '', 0, winreg.REG_SZ, command(exe))


def unregister(root: str = ROOT) -> None:
    for extension in EXTENSIONS:
        for path in (key_path(extension, root) + r'\command', key_path(extension, root)):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
            except FileNotFoundError:
                pass
