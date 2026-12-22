# -*- coding: utf-8 -*-
"""Percorsi completi dei programmi di Windows: cosi' un file con lo stesso nome messo nella cartella del programma
(o in quella di lavoro) non puo' essere eseguito al posto di quello vero."""

import os


def windows_dir() -> str:
    return os.environ.get('SystemRoot') or r'C:\Windows'


def _full(name: str, *parts: str) -> str:
    path = os.path.join(windows_dir(), *parts)
    return path if os.path.isfile(path) else name       # fuori da Windows (o test) resta il nome


def system32(name: str) -> str:
    return _full(name, 'System32', name if name.lower().endswith('.exe') else name + '.exe')


def powershell() -> str:
    return _full('powershell', 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')


def explorer() -> str:
    return _full('explorer.exe', 'explorer.exe')
