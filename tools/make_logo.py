"""Rigenera resources/logo.ico e resources/images/logo.png dall'icona predefinita (utils/app_icons.py).

Uso (dalla cartella del progetto):  .venv/Scripts/python tools/make_logo.py
Poi:  .venv/Scripts/pyside6-rcc.exe resources/resource.qrc -o resource_rc.py
"""
import os
import struct
import sys

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from utils import app_icons  # noqa: E402


def png_bytes(name, size):
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    app_icons.image(name, size).save(buf, 'PNG')
    return bytes(data)


def main():
    app = QApplication([])  # noqa: F841
    sizes = app_icons.SIZES
    datas = [png_bytes(app_icons.DEFAULT, s) for s in sizes]
    out = struct.pack('<HHH', 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    body = b''
    for s, d in zip(sizes, datas):
        out += struct.pack('<BBBBHHII', s % 256, s % 256, 0, 0, 1, 32, len(d), offset + len(body))
        body += d
    with open('resources/logo.ico', 'wb') as f:
        f.write(out + body)
    app_icons.image(app_icons.DEFAULT, 256).save('resources/images/logo.png')
    print('logo.ico e logo.png rigenerati')


if __name__ == '__main__':
    main()
