# -*- coding: utf-8 -*-

"""Scrive il file con nome, versione e autore che PyInstaller inserisce nell'.exe.

Uso:  .venv/Scripts/python tools/make_version_info.py build/version_info.txt
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from utils.constants import APP_NAME, APP_VERSION  # noqa: E402


def version_info(name: str = APP_NAME, version: str = APP_VERSION) -> str:
    numbers = tuple((list(int(n) for n in version.split('.')) + [0, 0, 0, 0])[:4])
    fields = (('CompanyName', 'Rahl81'), ('FileDescription', name), ('FileVersion', version),
              ('InternalName', 'Lingo'), ('LegalCopyright', 'Rahl81; based on the work of voky1 (MIT license)'),
              ('OriginalFilename', 'Lingo.exe'), ('ProductName', name), ('ProductVersion', version))
    strings = ', '.join(f'StringStruct({k!r}, {v!r})' for k, v in fields)
    return (f'VSVersionInfo(\n'
            f'  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),\n'
            f'  kids=[StringFileInfo([StringTable(\'040904B0\', [{strings}])]),\n'
            f'        VarFileInfo([VarStruct(\'Translation\', [1033, 1200])])])\n')


if __name__ == '__main__':
    target = sys.argv[1]
    os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    with open(target, 'w', encoding='utf-8') as fp:
        fp.write(version_info())
