# -*- coding: utf-8 -*-

import os
import sys
import glob

# I file passati da Windows ("Apri con Lingo"): si leggono qui, prima di cambiare cartella
ARGUMENT_FILES = [os.path.abspath(a) for a in sys.argv[1:] if os.path.isfile(a)]

# Tutti i percorsi del programma (prefs/, fonts/, dictionary/) sono relativi alla cartella corrente.
# Va impostata PRIMA di importare i moduli del progetto: alcuni leggono la configurazione all'import.
# Accanto all'.exe se il programma è compilato, altrimenti la cartella di main.py.
os.chdir(os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__)))

if '--uninstall-cleanup' in sys.argv:   # lo chiama il disinstallatore: toglie le chiavi salvate da Lingo
    from engines import credentials
    for name in (credentials.KEY_DEEPL, credentials.KEY_OPENAI, credentials.KEY_CLAUDE, credentials.KEY_PROXY):
        try:
            if not os.environ.get('LINGO_PROVA'):    # le prove non toccano le chiavi vere
                credentials.delete_key(name)
        except credentials.CredentialError:
            pass
    sys.exit(0)

if '--selftest' in sys.argv:  # autodiagnosi (vedi selftest.py): prova le parti critiche senza aprire la finestra
    import selftest
    i = sys.argv.index('--selftest')
    sys.exit(selftest.run(sys.argv[i + 1] if len(sys.argv) > i + 1 else 'selftest.txt'))

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase

from engines.credentials import migrate_plaintext_deepl_key
from engines.proxy_secret import migrate_plaintext_password
from windows.main_window import MainWindow
from windows.splash_dialog import SplashDialog
from windows import welcome_dialog

from singletons.state import app_state

from storages.packages import PackagesStorage
from storages.dictionaries import DictionariesStorage

from themes import palettes
from themes.stylesheet import apply_theme
from widgets import festive
from singletons.config import config
from utils import app_icons, app_log, button_labels, installed, qt_translations, shell_menu, single_window
from singletons.interface import interface
from engines import backup
from utils.constants import APP_VERSION

import resource_rc


def main():
    sys.argv += ['-style', 'windows']
    app_log.setup(APP_VERSION)      # registro su file (logs/sims4translator.log)
    backup.take_installer_choice()
    installed.refresh_version()

    app = QApplication(sys.argv)

    # con un file da aprire e Lingo gia' aperto, lo si passa a quella finestra
    files = single_window.files_from(ARGUMENT_FILES)
    name = single_window.channel(sys.executable if getattr(sys, 'frozen', False) else __file__)
    first = single_window.is_first(name)
    if files and not first and single_window.send(name, files):
        sys.exit(0)
    receiver = single_window.Receiver(name, files, app) if first else None
    if receiver is None and files:
        receiver = single_window.Receiver(name + '-altra', files, app)     # la prima non risponde: si apre qui

    migrate_plaintext_deepl_key()  # sposta la vecchia chiave DeepL da config.xml al Gestore credenziali
    migrate_plaintext_password()   # idem per l'eventuale password del proxy

    packages_storage = PackagesStorage()
    dictionaries_storage = DictionariesStorage()

    app_state.set_packages_storage(packages_storage)
    app_state.set_dictionaries_storage(dictionaries_storage)

    for path in glob.glob('fonts/*.ttf'):
        QFontDatabase.addApplicationFont(os.path.abspath(path))

    apply_theme(app)
    app_icons.apply(app_icons.valid(config.value('interface', 'icon')))      # anche per il benvenuto
    to_set_up = False               # scelto al primo avvio un motore che ha ancora bisogno di chiave o di Ollama
    if welcome_dialog.needed():
        welcome = welcome_dialog.WelcomeDialog()
        if not welcome.exec():
            sys.exit(0)             # chiusa senza scegliere: la domanda torna al prossimo avvio
        to_set_up = welcome.engine_choice is not None

    qt_translations.install(app)    # menu standard delle caselle (Annulla, Taglia, Copia...) nella lingua scelta
    button_labels.install(app)      # Sì/No/Annulla... nella lingua dell'interfaccia

    window = MainWindow()
    exe = shell_menu.program()
    if shell_menu.is_registered(exe):              # il testo della voce segue la lingua di Lingo
        try:
            shell_menu.register(exe, interface.text('ShellMenu', 'Open with Lingo'))
        except OSError:
            pass
    app_icons.apply(app_icons.valid(config.value('interface', 'icon')), window)
    if palettes.current().NAME == 'xmas':
        festive.install(app, window)        # ghirlanda, neve e lucine (tema Natale)
    def open_window():
        window.show()
        QTimer.singleShot(800, window.after_start)     # lavoro da recuperare, poi la proposta unica al primo avvio
        if to_set_up:
            QTimer.singleShot(900, window.set_up_engine)
        if receiver is not None:
            QTimer.singleShot(1000, lambda: receiver.ready(window.open_from_windows))

    def quit_from_splash():
        window.scan_dialog.close()      # ferma la scansione
        app.quit()

    # chi apre un file da Windows vuole quel file: niente scansione all'avvio
    splash = SplashDialog(window.scan_dialog) if config.value('scan', 'on_start') and not files else None
    if splash:
        splash.ready.connect(open_window)
        splash.closed.connect(quit_from_splash)
    if splash and window.scan_dialog.start_background_scan():
        config.set_value('scan', 'asked', True)      # la scansione si fa gia': niente proposta
        splash.show()
    else:
        open_window()

    exit_status = app.exec()

    app.setStyleSheet('')

    sys.exit(exit_status)


if __name__ == '__main__':
    main()
