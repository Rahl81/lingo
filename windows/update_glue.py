# -*- coding: utf-8 -*-
"""Aggiornamento automatico: controllo, richiesta di conferma, download e riavvio.

Non si installa mai nulla senza il permesso dell'utente (vedi engines/updater.py per le regole di sicurezza).
"""

import json
import os
import shutil
from dataclasses import asdict
from datetime import date

from PySide6.QtCore import QThread, QTimer, QUrl, Signal, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QProgressDialog

from engines import updater
from singletons.config import config
from singletons.interface import interface
from storages.recovery import recovery
from utils.app_log import log
from utils.constants import APP_NAME, APP_VERSION
from utils.safe_write import replacing
from windows.update_dialog import UpdateDialog, page_url

_threads = []

# L'ultima versione nuova trovata: cosi' la finestra ricompare a ogni avvio senza richiedere di nuovo a GitHub.
# Non serve fidarsi del file: quello che si scarica deve comunque avere impronta e firma giuste.
CACHE = './prefs/update_release.json'


def save_release(release) -> None:
    """Ricorda la versione trovata; con None la dimentica."""
    try:
        if release is None:
            if os.path.exists(CACHE):
                os.remove(CACHE)
            return
        with replacing(CACHE) as tmp:
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(asdict(release), f, ensure_ascii=False)
    except OSError as e:
        log.warning('Impossibile ricordare la versione nuova: %s', e)


def load_release():
    """La versione ricordata, solo se e' ancora piu' nuova di quella in uso."""
    try:
        with open(CACHE, encoding='utf-8') as f:
            release = updater.Release(**json.load(f))
        return release if updater.is_newer(release.version) else None
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def _keep(thread):
    _threads.append(thread)
    thread.finished.connect(lambda t=thread: _threads.remove(t) if t in _threads else None)


def stop_threads() -> None:
    """All'uscita: il controllo in corso si lascia finire (ha un tempo massimo), lo scaricamento si interrompe."""
    for thread in list(_threads):
        if isinstance(thread, DownloadWorker):
            thread.stop = True
        thread.wait(30000)


class CheckWorker(QThread):
    done = Signal(object)

    def run(self):
        self.done.emit(updater.check())


class DownloadWorker(QThread):
    """Scarica lo zip, ne controlla l'impronta e lo estrae in una cartella temporanea."""
    progress = Signal(int)
    done = Signal(str, str)              # cartella del programma nuovo ('' se fallito), messaggio

    def __init__(self, release, parent=None):
        super().__init__(parent)
        self.release = release
        self.stop = False

    def run(self):
        path, msg = updater.download(self.release, lambda p: self.progress.emit(int(p)), lambda: self.stop)
        if not path:
            self.done.emit('', msg)
            return
        self.progress.emit(-1)
        root, msg = updater.stage(path)
        if not root:
            shutil.rmtree(os.path.dirname(path), ignore_errors=True)
            self.done.emit('', msg)
            return
        os.remove(path)                     # lo zip non serve piu': resta solo la cartella estratta
        self.done.emit(root, 'ok')


class UpdateMixin:

    def update_setup(self) -> None:
        self.__update_busy = False
        self.__update_release = None
        QApplication.instance().aboutToQuit.connect(stop_threads)
        self.action_check_updates.triggered.connect(self.update_clicked)

    def update_t(self, text: str) -> str:
        return interface.text('Update', text)

    def update_retranslate(self) -> None:
        self.action_check_updates.setText(interface.text('Update', 'Check for updates...'))
        self.update_show_alert(config.value('update', 'available'))

    def update_show_alert(self, version: str) -> None:
        """Colora il pulsante 'Aggiornamento' se la versione indicata e' piu' nuova di quella in uso."""
        text = ''
        if version and updater.is_newer(version):
            text = interface.text('Update', 'Version {} is available: click to update.').format(version)
        self.sidebar.set_alert(self.action_check_updates, text)

    def update_clicked(self) -> None:
        """Dal menu o dalla barra laterale: se la versione nuova e' gia' nota la propone, altrimenti controlla."""
        if self.__update_release is not None:
            self.update_offer(self.__update_release)
        else:
            self.update_check_manual()

    # --- controllo -----------------------------------------------------------------------------------------------

    def update_start(self) -> None:
        """All'avvio, a finestra pronta: controlla in silenzio (al massimo una volta al giorno). Se una versione
        nuova e' gia' nota, la finestra ricompare senza ricontrollare."""
        if not config.value('update', 'check') or not updater.can_apply():
            return
        today = date.today().isoformat()
        if config.value('update', 'last') == today:
            release = load_release()
            if release is not None:
                self.__update_release = release
                if config.value('update', 'popup'):
                    QTimer.singleShot(4000, lambda: self.update_offer(release))
            return
        QTimer.singleShot(4000, lambda: self.update_run_check(True))

    def update_check_manual(self) -> None:
        self.update_run_check(False)

    def update_run_check(self, silent: bool) -> None:
        if self.__update_busy:
            return
        self.__update_busy = True
        worker = CheckWorker()
        worker.done.connect(lambda result, s=silent: self.update_on_result(result, s))
        _keep(worker)
        worker.start()

    def update_on_result(self, result, silent: bool) -> None:
        self.__update_busy = False
        t = lambda s: interface.text('Update', s)
        if result.status != updater.ERROR:
            config.set_value('update', 'last', date.today().isoformat())
        log.info('Controllo aggiornamenti: %s %s', result.status, result.message or '')
        if result.status != updater.ERROR:
            self.__update_release = result.release if result.status == updater.NEWER else None
            version = result.release.version if result.status == updater.NEWER else ''
            config.set_value('update', 'available', version)
            save_release(self.__update_release)
            self.update_show_alert(version)
        if result.status == updater.NEWER:
            if not silent or config.value('update', 'popup'):
                self.update_offer(result.release)
        elif silent:
            return
        elif result.status == updater.CURRENT:
            QMessageBox.information(self, t('Updates'), t('You have the latest version ({}).').format(APP_VERSION))
        elif result.status == updater.NO_FILE:
            text = t('Version {} is out, but it has no download for this program yet. Open the releases page?')
            if QMessageBox.question(self, t('Updates'), text.format(result.message)) == QMessageBox.StandardButton.Yes:
                QDesktopServices.openUrl(QUrl(updater.RELEASES_PAGE))
        else:
            QMessageBox.warning(self, t('Updates'), t('Could not check for updates now. Check the internet '
                                                      'connection and try again later.'))

    # --- scarico e installazione ---------------------------------------------------------------------------------

    def update_offer(self, release) -> None:
        dialog = UpdateDialog(release, updater.can_apply(), bool(config.value('update', 'popup')), self)
        answer = dialog.exec()
        config.set_value('update', 'popup', not dialog.cb_hide.isChecked())
        config.save()
        if answer != QDialog.DialogCode.Accepted:
            return
        if not updater.can_apply():
            QDesktopServices.openUrl(QUrl(page_url(release)))
            return
        self.update_download(release)

    def update_download(self, release) -> None:
        t = lambda s: interface.text('Update', s)
        dialog = QProgressDialog(t('Downloading version {}...').format(release.version), t('Cancel'), 0, 100, self)
        dialog.setWindowTitle(t('Updates'))
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        worker = DownloadWorker(release)
        dialog.canceled.connect(lambda: setattr(worker, 'stop', True))

        def progress(p):
            if p < 0:
                dialog.setLabelText(t('Preparing the new version...'))
                dialog.setRange(0, 0)
            else:
                dialog.setValue(p)

        worker.progress.connect(progress)
        worker.done.connect(lambda root, msg: self.update_downloaded(dialog, release, root, msg))
        _keep(worker)
        worker.start()
        dialog.show()

    def update_downloaded(self, dialog, release, root: str, msg: str) -> None:
        t = lambda s: interface.text('Update', s)
        dialog.close()
        if not root:
            if msg != 'stopped':
                log.warning('Aggiornamento non riuscito: %s', msg)
                QMessageBox.warning(self, t('Updates'), t('The update could not be downloaded or did not pass the '
                                                          'safety checks, so nothing was changed.\n\n{}').format(msg))
            return
        text = t('Version {} is ready. {} will close (asking to save, if needed), update and open again by itself. '
                 'Continue?').format(release.version, APP_NAME)
        if QMessageBox.question(self, t('Updates'), text) != QMessageBox.StandardButton.Yes or not self.check_modified(True):
            shutil.rmtree(updater.temp_folder(root), ignore_errors=True)
            return
        try:
            updater.launch(updater.app_dir(), root)
        except OSError as e:
            log.warning('Impossibile avviare l\'aggiornamento: %s', e)
            QMessageBox.warning(self, t('Updates'), t('The update could not be started. Nothing was changed.'))
            return
        log.info('Aggiornamento alla %s: il programma si chiude e si riapre', release.version)
        config.save()
        recovery.finish()
        self.scan_dialog.close()
        QApplication.instance().quit()
