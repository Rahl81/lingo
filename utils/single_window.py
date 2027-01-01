# -*- coding: utf-8 -*-
"""Una sola finestra per i file aperti da Windows: se Lingo e' gia' aperto, il file passa a quello.

Ogni copia di Lingo (cartella) ha il suo canale: la copia di prova non parla con quella installata. Con piu' file
selezionati Windows avvia Lingo una volta per file: il primo tiene la finestra, gli altri gli passano il nome."""

import ctypes
import hashlib
import json
import os
import time
from typing import Callable, List

from PySide6.QtCore import QObject, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

SUPPORTED = ('.package', '.stbl', '.xml', '.json', '.binary', '.ts4script')
GATHER_MS = 900          # quanto si aspettano gli altri file della stessa selezione
_mutexes = []            # restano aperti finche' il programma vive


def files_from(arguments: List[str]) -> List[str]:
    """I file da aprire tra gli argomenti, con il percorso completo."""
    return [os.path.abspath(a) for a in arguments if a.lower().endswith(SUPPORTED) and os.path.isfile(a)]


def channel(program: str) -> str:
    return 'lingo-' + hashlib.sha1(os.path.normcase(os.path.abspath(program)).encode('utf-8')).hexdigest()[:16]


def is_first(name: str) -> bool:
    """True per la prima copia aperta (su Windows lo decide il sistema, anche se partono insieme)."""
    if os.name != 'nt':
        return True
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel.CreateMutexW(None, False, name)
    if ctypes.get_last_error() == 183:       # ERROR_ALREADY_EXISTS
        kernel.CloseHandle(ctypes.c_void_p(handle))
        return False
    _mutexes.append(handle)
    return True


def send(name: str, files: List[str], timeout: float = 20.0) -> bool:
    """Passa i file alla finestra gia' aperta. False se non risponde."""
    if os.name == 'nt':
        ctypes.windll.user32.AllowSetForegroundWindow(-1)       # puo' venire in primo piano
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        socket = QLocalSocket()
        socket.connectToServer(name)
        if socket.waitForConnected(500):
            socket.write(json.dumps(files).encode('utf-8') + b'\n')
            socket.flush()
            while time.monotonic() < end:
                if socket.waitForReadyRead(200) or socket.bytesAvailable():
                    return True
                QApplication.processEvents()
            return False
        time.sleep(0.2)
    return False


class Receiver(QObject):
    """Riceve i file dalle altre copie e li consegna quando la finestra e' pronta."""

    def __init__(self, name: str, files: List[str] = (), parent=None):
        super().__init__(parent)
        self.files = list(files)
        self.__open: Callable[[List[str]], bool] = None
        self.__timer = QTimer(self)
        self.__timer.setSingleShot(True)
        self.__timer.timeout.connect(self.deliver)
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self.__accept)
        self.server.listen(name)

    def __accept(self) -> None:
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            socket.readyRead.connect(lambda s=socket: self.__read(s))
            self.__read(socket)

    def __read(self, socket) -> None:
        if not socket.canReadLine():
            return
        try:
            files = json.loads(bytes(socket.readLine()).decode('utf-8'))
            self.add(files_from([str(f) for f in files]))
        except (ValueError, TypeError):
            pass
        socket.write(b'ok\n')
        socket.flush()

    def add(self, files: List[str]) -> None:
        self.files.extend(f for f in files if f not in self.files)
        if self.__open is not None:
            self.__timer.start(GATHER_MS)

    def ready(self, open_files: Callable[[List[str]], bool]) -> None:
        """La finestra c'e'. `open_files` restituisce False se adesso non puo' (si riprova)."""
        self.__open = open_files
        if self.files:
            self.__timer.start(GATHER_MS)

    def deliver(self) -> None:
        if not self.files or self.__open is None:
            return
        files, self.files = self.files, []
        if not self.__open(files):
            self.files = files + [f for f in self.files if f not in files]
            self.__timer.start(1000)
