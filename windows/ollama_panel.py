# -*- coding: utf-8 -*-

import sys
import webbrowser

from PySide6.QtCore import QProcess, QThread, Qt, Signal
from PySide6.QtWidgets import QApplication, QComboBox, QGroupBox, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, \
    QVBoxLayout

from engines import ollama_tools
from singletons.interface import interface

_running = []       # thread in corso: restano vivi finche' non finiscono, anche se la finestra si chiude


class InfoWorker(QThread):
    """Guarda la scheda video, se Ollama c'e' e quali modelli ha, senza bloccare la finestra."""
    found = Signal(object, object, object)       # scheda video, modelli installati (None = non risponde), exe

    def run(self):
        self.found.emit(ollama_tools.gpu_info(), ollama_tools.installed_models(), ollama_tools.find_exe())


class ReleaseWorker(QThread):
    """Cerca su GitHub l'ultima versione di Ollama."""
    found = Signal(object)

    def run(self):
        self.found.emit(ollama_tools.latest_release())


class UpdateWorker(QThread):
    """Controlla se Ollama e i modelli installati hanno aggiornamenti (non scarica nulla)."""
    found = Signal(object)

    def run(self):
        self.found.emit(ollama_tools.check_updates())


class PullWorker(QThread):
    progress = Signal(str, float)               # stato, percentuale (-1 = non si sa)
    done = Signal(bool, str)

    def __init__(self, tag, parent=None):
        super().__init__(parent)
        self.tag = tag
        self.__stop = False

    def stop(self):
        self.__stop = True

    def run(self):
        ok, message = ollama_tools.pull_model(
            self.tag, lambda s, p: self.progress.emit(s, -1.0 if p is None else p), lambda: self.__stop)
        self.done.emit(ok, message)


class InstallWorker(QThread):
    """Scarica l'installer di Ollama, lo controlla, lo esegue e aspetta che Ollama risponda."""
    phase = Signal(str)                          # 'download' | 'check' | 'install' | 'wait'
    progress = Signal(float)                     # percentuale dello scaricamento (-1 = non si sa)
    done = Signal(bool, str)

    def __init__(self, release, parent=None):
        super().__init__(parent)
        self.release = release
        self.__stop = False

    def stop(self):
        self.__stop = True

    def run(self):
        self.phase.emit('download')
        path, message = ollama_tools.download_installer(self.release, self.progress.emit, lambda: self.__stop)
        if not path:
            self.done.emit(False, message)
            return
        try:
            self.phase.emit('install')
            ok, detail = ollama_tools.run_installer(path)
            if not ok:
                self.done.emit(False, detail)
                return
            self.phase.emit('wait')
            running = ollama_tools.wait_for_server(25.0)
            if not running and ollama_tools.start_server():            # l'installer non l'ha avviato: lo avvio io
                running = ollama_tools.wait_for_server(25.0)
            self.done.emit(True, 'running' if running else 'installed')
        finally:
            ollama_tools.cleanup_installer(path)


def _keep(thread):
    _running.append(thread)
    thread.finished.connect(lambda t=thread: _running.remove(t) if t in _running else None)


def _start(thread):
    _keep(thread)
    thread.finished.connect(thread.deleteLater)
    thread.start()
    return thread


class OllamaPanel(QGroupBox):
    """Installazione di Ollama, scelta e scaricamento dei modelli in base alla scheda video, aggiornamenti."""

    model_chosen = Signal(str)                   # tag del modello da usare

    def __init__(self, parent=None):
        super().__init__(parent)

        self.__gpu = None
        self.__models = None                      # None = Ollama non risponde
        self.__exe = None
        self.__loaded = False
        self.__info_worker = None
        self.__pull_worker = None
        self.__install_worker = None
        self.__queue = []                         # modelli ancora da scaricare (aggiornamenti in fila)
        self.__current_tag = ''
        self.__offer_pending = False
        self.__ollama_update = None               # Release piu' recente, se Ollama e' vecchio
        self.__outdated = []                      # modelli con un aggiornamento

        self.lbl_gpu = QLabel(self)
        self.lbl_gpu.setWordWrap(True)
        self.lbl_status = QLabel(self)
        self.lbl_status.setWordWrap(True)

        self.btn_install = QPushButton(self)
        self.btn_start = QPushButton(self)
        row_ollama = QHBoxLayout()
        for b in (self.btn_install, self.btn_start):
            row_ollama.addWidget(b)
        row_ollama.addStretch()

        self.lbl_model = QLabel(self)
        self.cb_models = QComboBox(self)
        self.lbl_note = QLabel(self)
        self.lbl_note.setObjectName('muted')
        self.lbl_note.setWordWrap(True)

        self.btn_pull = QPushButton(self)
        self.btn_use = QPushButton(self)
        self.btn_refresh = QPushButton(self)
        self.btn_updates = QPushButton(self)
        self.btn_update_models = QPushButton(self)
        row_model = QHBoxLayout()
        for b in (self.btn_pull, self.btn_use, self.btn_refresh):
            row_model.addWidget(b)
        row_model.addStretch()
        row_updates = QHBoxLayout()
        for b in (self.btn_updates, self.btn_update_models):
            row_updates.addWidget(b)
        row_updates.addStretch()

        self.lbl_updates = QLabel(self)
        self.lbl_updates.setWordWrap(True)
        self.lbl_updates.setObjectName('muted')

        self.progress = QProgressBar(self)
        self.progress.setObjectName('modernbar')
        self.progress.setRange(0, 100)
        self.progress.setFixedHeight(10)
        self.progress.setTextVisible(False)               # la percentuale e' scritta sotto, la barra resta sottile
        self.btn_cancel = QPushButton(self)
        self.lbl_progress = QLabel(self)
        self.lbl_progress.setObjectName('muted')
        self.lbl_progress.setWordWrap(True)
        row_progress = QHBoxLayout()
        row_progress.addWidget(self.progress, 1)
        row_progress.addWidget(self.btn_cancel)

        layout = QVBoxLayout(self)
        for item in (self.lbl_gpu, self.lbl_status):
            layout.addWidget(item)
        layout.addLayout(row_ollama)
        layout.addWidget(self.lbl_model)
        layout.addWidget(self.cb_models)
        layout.addWidget(self.lbl_note)
        layout.addLayout(row_model)
        layout.addLayout(row_updates)
        layout.addWidget(self.lbl_updates)
        layout.addLayout(row_progress)
        layout.addWidget(self.lbl_progress)

        self.progress.setVisible(False)
        self.btn_cancel.setVisible(False)
        self.lbl_progress.setVisible(False)
        self.lbl_updates.setVisible(False)

        self.btn_install.clicked.connect(self.install_clicked)
        self.btn_start.clicked.connect(self.start_ollama)
        self.btn_pull.clicked.connect(self.pull_clicked)
        self.btn_use.clicked.connect(self.use_clicked)
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_updates.clicked.connect(self.check_updates)
        self.btn_update_models.clicked.connect(self.update_models_clicked)
        self.btn_cancel.clicked.connect(self.cancel_work)
        self.cb_models.currentIndexChanged.connect(self.update_buttons)
        self.cb_models.activated.connect(self.user_chose)
        self.destroyed.connect(lambda *_: self.shutdown())

        self.retranslate()
        self.update_all()

    # --- testi --------------------------------------------------------------------------------------------------

    @staticmethod
    def t(text):
        return interface.text('OptionsDialog', text)

    def retranslate(self):
        t = self.t
        self.setTitle(t('Ollama (local and free)'))
        self.btn_start.setText(t('Start Ollama'))
        self.lbl_model.setText(t('Model for your computer'))
        self.btn_pull.setText(t('Download the model'))
        self.btn_use.setText(t('Use this model'))
        self.btn_refresh.setText(t('Check again'))
        self.btn_updates.setText(t('Check for updates'))
        self.btn_update_models.setText(t('Update the models'))
        self.btn_cancel.setText(t('Stop'))
        self.update_all()

    # --- stato --------------------------------------------------------------------------------------------------

    @property
    def busy(self):
        return any(w is not None and w.isRunning() for w in (self.__pull_worker, self.__install_worker))

    def showEvent(self, event):
        super().showEvent(event)
        if not self.__loaded:
            self.refresh()

    def user_chose(self, _index=0):
        self.__current_tag = self.selected_tag()

    def set_current_tag(self, tag):
        self.__current_tag = (tag or '').strip()
        self.fill_models()

    def refresh(self):
        if self.__info_worker is not None and self.__info_worker.isRunning():
            return
        self.__loaded = True
        self.lbl_status.setText(self.t('Looking for Ollama...'))
        worker = InfoWorker(self)
        worker.found.connect(self.apply_info)
        self.__info_worker = worker
        _start(worker)

    def apply_info(self, gpu, models, exe):
        self.__gpu, self.__models, self.__exe = gpu, models, exe
        self.__loaded = True
        self.update_all()
        self.maybe_offer_install()

    @property
    def missing(self):
        """Ollama non e' installato (e non risponde)."""
        return self.__loaded and self.__models is None and not self.__exe

    def ensure_ollama(self):
        """Chiamata quando l'utente sceglie Ollama come servizio: se manca, propone di installarlo."""
        self.__offer_pending = True
        if self.__loaded:
            self.maybe_offer_install()
        else:
            self.refresh()

    def maybe_offer_install(self):
        if self.__offer_pending and self.__loaded:
            self.__offer_pending = False
            if self.missing and not self.busy:
                self.install_clicked()

    @property
    def vram(self):
        return ollama_tools.vram_gb(self.__gpu)

    def update_all(self):
        t = self.t
        running = self.__models is not None
        if not self.__loaded:
            self.lbl_gpu.setText('')
            self.lbl_status.setText('')
        else:
            if self.__gpu:
                name, mb = self.__gpu
                self.lbl_gpu.setText(t('Video card: {} ({} GB of video memory)').format(name, round(mb / 1024))
                                     if mb else t('Video card: {} (memory not detected)').format(name))
            else:
                self.lbl_gpu.setText(t('No video card detected: only the lightest models will run, and slowly.'))

            if running:
                self.lbl_status.setText(t('Ollama is running. Models already on this computer: {}').format(len(self.__models)))
            elif self.__exe:
                self.lbl_status.setText(t('Ollama is installed but not running.'))
            else:
                self.lbl_status.setText(t('Ollama is not installed on this computer.'))

        self.btn_start.setVisible(self.__loaded and not running and bool(self.__exe))
        if self.__ollama_update is not None:
            self.btn_install.setText(t('Update Ollama to {}').format(self.__ollama_update.version))
        else:
            self.btn_install.setText(t('Install Ollama'))
        self.btn_install.setVisible((self.missing or self.__ollama_update is not None) and not self.busy)
        self.btn_update_models.setVisible(bool(self.__outdated))
        self.fill_models()

    def fill_models(self):
        t = self.t
        names = self.__models or []
        best = ollama_tools.best_model(self.vram) if self.__loaded else None
        keep = self.__current_tag            # il modello in uso o quello scelto dall'utente; altrimenti il consigliato
        self.cb_models.blockSignals(True)
        self.cb_models.clear()
        for m in ollama_tools.RECOMMENDED:
            text = f'{m.name}  (~{m.size_gb:.1f} GB)'
            if best and m.tag == best.tag:
                text += '  - ' + t('recommended for you')
            if self.__loaded and not ollama_tools.fits(m, self.vram):
                text += '  - ' + t('too big for your video card')
            if ollama_tools.is_installed(m.tag, names):
                text += '  - ' + t('installed')
            self.cb_models.addItem(text, m.tag)
        # un modello gia' scritto a mano nelle impostazioni ma non in elenco compare comunque
        if keep and self.cb_models.findData(keep) < 0:
            self.cb_models.addItem(keep, keep)
        index = self.cb_models.findData(keep)
        if index < 0 and best:
            index = self.cb_models.findData(best.tag)
        self.cb_models.setCurrentIndex(max(0, index))
        self.cb_models.blockSignals(False)
        self.update_buttons()

    def selected_tag(self):
        return self.cb_models.currentData() or ''

    def update_buttons(self):
        tag = self.selected_tag()
        model = ollama_tools.model_by_tag(tag)
        names = self.__models or []
        installed = ollama_tools.is_installed(tag, names)
        busy = self.busy
        note = ollama_tools.model_note(model) if model else ''
        self.lbl_note.setText(note[:1].upper() + note[1:])
        self.btn_pull.setEnabled(bool(tag) and self.__models is not None and not installed and not busy)
        # solo un modello che c'e' davvero: finche' la ricerca non e' finita (o Ollama e' spento) non si sa, e sceglierne
        # uno non scaricato farebbe fallire ogni traduzione
        self.btn_use.setEnabled(bool(tag) and not busy and installed)
        for b in (self.btn_refresh, self.btn_updates, self.btn_update_models, self.btn_install, self.btn_start):
            b.setEnabled(not busy)

    # --- avvio di Ollama ----------------------------------------------------------------------------------------

    def start_ollama(self):
        if ollama_tools.start_server(self.__exe):
            self.lbl_status.setText(self.t('Starting Ollama...'))
            QThread.msleep(2500)
        self.refresh()

    # --- installazione ------------------------------------------------------------------------------------------

    def confirm_install(self, release):
        """Chiede il permesso prima di scaricare e installare: sono circa 2 GB, da GitHub, e poi si esegue un programma."""
        text = self.t('Download and install Ollama {} (about {} GB) from the official Ollama page on GitHub? '
                      'The file is checked (fingerprint and digital signature) before it runs, and Ollama installs '
                      'in your Windows profile. You can stop the download.').format(
            release.version, f'{release.size / 1024 ** 3:.1f}' if release.size else '?')
        return QMessageBox.question(self, self.t('Install Ollama'), text) == QMessageBox.StandardButton.Yes

    def install_clicked(self):
        if self.busy:
            return
        self.lbl_progress.setVisible(True)
        self.lbl_progress.setText(self.t('Looking for the latest version of Ollama...'))
        if self.__ollama_update is not None:                  # aggiornamento: l'ultima versione e' gia' nota
            self.offer_release(self.__ollama_update)
            return
        worker = ReleaseWorker(self)
        worker.found.connect(self.offer_release)
        _start(worker)

    def offer_release(self, release):
        if release is None:
            self.lbl_progress.setText(self.t('Could not reach GitHub to find the latest Ollama. The official '
                                             'download page opens instead.'))
            webbrowser.open(ollama_tools.DOWNLOAD_PAGE)
            return
        if not self.confirm_install(release):
            self.lbl_progress.setVisible(False)
            return
        worker = InstallWorker(release, self)
        worker.phase.connect(self.install_phase)
        worker.progress.connect(self.install_progress)
        worker.done.connect(self.install_done)
        self.__install_worker = worker
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(True)
        self.btn_cancel.setVisible(True)
        _start(worker)
        self.update_buttons()

    def install_phase(self, phase):
        if phase == 'download':
            self.lbl_progress.setText(self.t('Downloading Ollama...'))
        elif phase == 'install':
            self.progress.setRange(0, 0)
            self.btn_cancel.setVisible(False)                  # l'installazione non si puo' fermare a meta'
            self.lbl_progress.setText(self.t('Installing Ollama (it can take a few minutes)...'))
        elif phase == 'wait':
            self.lbl_progress.setText(self.t('Waiting for Ollama to start...'))

    def install_progress(self, percent):
        if percent < 0:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(int(percent))
            self.lbl_progress.setText(self.t('Downloading Ollama... {}%').format(int(percent)))

    def install_done(self, ok, message):
        self.progress.setRange(0, 100)
        self.progress.setVisible(False)
        self.btn_cancel.setVisible(False)
        self.__install_worker = None
        self.__ollama_update = None
        self.lbl_progress.setVisible(True)
        if ok and message == 'running':
            self.lbl_progress.setText(self.t('Ollama is installed and running.'))
        elif ok:
            self.lbl_progress.setText(self.t('Ollama is installed, but it did not start yet. Press "Start Ollama".'))
        else:
            self.lbl_progress.setText(self.t('Ollama was not installed: {}').format(message))
        self.refresh()
        if ok:
            self.restart_after_install()

    def restart_after_install(self):
        """Dopo l'installazione il programma si riavvia, cosi' vede Ollama con l'ambiente di Windows aggiornato."""
        self.inform(self.t('Ollama is installed. The program restarts now, then you can download the models.'))
        if not self.restart_app():
            self.lbl_progress.setText(self.t('Ollama is installed. Close and reopen the program to go on.'))

    def inform(self, text):
        QMessageBox.information(self, self.t('Install Ollama'), text)

    def restart_app(self):
        """Chiude il programma (chiedendo di salvare se serve) e lo riapre. False se non si e' chiuso."""
        app = QApplication.instance()
        app.closeAllWindows()
        if any(w.isVisible() for w in app.topLevelWidgets() if w.isWindow()):      # l'utente ha detto 'annulla'
            return False
        args = sys.argv[1:] if getattr(sys, 'frozen', False) else sys.argv
        QProcess.startDetached(sys.executable, args)
        app.quit()
        return True

    # --- modelli ------------------------------------------------------------------------------------------------

    def confirm_download(self, model):
        """Chiede il permesso prima di scaricare: il modello pesa diversi GB e arriva da internet."""
        text = self.t('Download "{}" (about {} GB) from the Ollama website? It needs free disk space and some '
                      'minutes. You can stop it at any time.').format(model.name if model else self.selected_tag(),
                                                                      f'{model.size_gb:.1f}' if model else '?')
        return QMessageBox.question(self, self.t('Download the model'), text) == QMessageBox.StandardButton.Yes

    def pull_clicked(self):
        tag = self.selected_tag()
        if not tag or self.__models is None:
            return
        if not self.confirm_download(ollama_tools.model_by_tag(tag)):
            return
        self.pull_next([tag])

    def pull_next(self, tags):
        """Scarica i modelli uno dopo l'altro."""
        self.__queue = list(tags)
        self.start_pull()

    def start_pull(self):
        if not self.__queue:
            return
        tag = self.__queue.pop(0)
        worker = PullWorker(tag, self)
        worker.progress.connect(self.pull_progress)
        worker.done.connect(self.pull_done)
        self.__pull_worker = worker
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(True)
        self.btn_cancel.setVisible(True)
        self.lbl_progress.setVisible(True)
        self.lbl_progress.setText(self.t('Starting the download...'))
        _start(worker)
        self.update_buttons()

    def pull_progress(self, status, percent):
        if percent < 0:
            self.progress.setRange(0, 0)               # barra "in attesa"
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(int(percent))
        self.lbl_progress.setText(status if percent < 0 else f'{status} - {int(percent)}%')

    def pull_done(self, ok, message):
        self.__pull_worker = None
        if ok and self.__queue:
            self.start_pull()
            return
        self.progress.setRange(0, 100)
        self.progress.setVisible(False)
        self.btn_cancel.setVisible(False)
        self.lbl_progress.setVisible(True)
        self.__queue = []
        if ok:
            self.__outdated = []
            self.lbl_progress.setText(self.t('Model downloaded. Press "Use this model".'))
        else:
            self.lbl_progress.setText(message)
        self.refresh()

    def cancel_work(self):
        self.__queue = []
        for worker in (self.__pull_worker, self.__install_worker):
            if worker is not None:
                worker.stop()
        self.lbl_progress.setText(self.t('Stopping...'))

    def use_clicked(self):
        tag = self.selected_tag()
        if tag:
            self.model_chosen.emit(tag)
            self.lbl_progress.setVisible(True)
            self.lbl_progress.setText(self.t('Ollama will be used with the model "{}".').format(tag))

    # --- aggiornamenti ------------------------------------------------------------------------------------------

    def check_updates(self):
        if self.busy:
            return
        self.lbl_updates.setVisible(True)
        self.lbl_updates.setText(self.t('Looking for updates...'))
        worker = UpdateWorker(self)
        worker.found.connect(self.apply_updates)
        _start(worker)

    def apply_updates(self, result):
        t = self.t
        lines = []
        version, latest = result.get('version'), result.get('latest')
        self.__ollama_update = None
        if version and latest:
            if ollama_tools.is_newer(latest.version, version):
                self.__ollama_update = latest
                lines.append(t('Ollama {} is installed; version {} is available.').format(version, latest.version))
            else:
                lines.append(t('Ollama {}: up to date.').format(version))
        elif not self.missing:
            lines.append(t('Could not check the Ollama version.'))

        models = result.get('models') or {}
        ok = [m for m, s in models.items() if s == ollama_tools.UP_TO_DATE]
        self.__outdated = [m for m, s in models.items() if s == ollama_tools.UPDATE_AVAILABLE]
        unknown = [m for m, s in models.items() if s == ollama_tools.UNKNOWN]
        if ok:
            lines.append(t('Models up to date: {}').format(', '.join(ok)))
        if self.__outdated:
            lines.append(t('Models with an update: {}').format(', '.join(self.__outdated)))
        if unknown:
            lines.append(t('Could not check: {}').format(', '.join(unknown)))
        if not models and not self.missing:
            lines.append(t('No models installed yet.'))
        self.lbl_updates.setVisible(True)
        self.lbl_updates.setText('\n'.join(lines))
        self.update_all()

    def confirm_update_models(self, tags):
        text = self.t('Update the models "{}"? Ollama downloads only the parts that changed.').format(', '.join(tags))
        return QMessageBox.question(self, self.t('Update the models'), text) == QMessageBox.StandardButton.Yes

    def update_models_clicked(self):
        if self.__outdated and not self.busy and self.confirm_update_models(self.__outdated):
            self.pull_next(self.__outdated)

    def shutdown(self):
        self.__queue = []
        for worker in (self.__pull_worker, self.__install_worker):
            if worker is not None:
                worker.stop()
