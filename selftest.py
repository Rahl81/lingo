# -*- coding: utf-8 -*-

"""Autodiagnosi: main.py --selftest [file]. Prova le parti che dentro l'.exe possono rompersi in silenzio.

Scrive il risultato in selftest.txt (o nel file indicato) e termina con codice 0 se tutto è a posto.
Usa una chiave finta e la cancella subito: non tocca le chiavi vere dell'utente.
"""

import os
import sys
import traceback


def run(path: str) -> int:
    lines, failures = [], 0

    def check(name, fn):
        nonlocal failures
        try:
            lines.append(f'OK    {name}: {fn()}')
        except Exception:
            failures += 1
            lines.append(f'ERRORE {name}:\n' + traceback.format_exc())

    def keyring_roundtrip():
        import keyring
        from engines import credentials
        service, user = 'Lingo-Sims4Translator-selftest', 'prova'
        keyring.set_password(service, user, 'valore-finto')
        ok = keyring.get_password(service, user) == 'valore-finto'
        keyring.delete_password(service, user)
        gone = keyring.get_password(service, user) is None
        assert ok and gone, 'scrittura/lettura/cancellazione non riuscite'
        return type(keyring.get_keyring()).__name__

    def claude_sdk():
        import anthropic
        from engines.claude import ClaudeEngine
        client = anthropic.Anthropic(api_key='finta', base_url='http://127.0.0.1:9',
                                     http_client=anthropic.DefaultHttpxClient())
        client.close()
        return f'anthropic {anthropic.__version__}, motore {ClaudeEngine.name}'

    def prompt():
        import os
        from engines.prompt import RULES_FILE, build_system_prompt, rules_warning
        text = build_system_prompt()
        if os.path.isfile(RULES_FILE):      # la versione pubblica non ha regole proprie
            assert 'MANDATORY GLOSSARY' in text, 'glossario assente: ' + str(rules_warning())
        return f'{len(text)} caratteri, avviso: {rules_warning()}'

    def signature():
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives import serialization
        import base64
        from engines import signing
        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
        sig = base64.b64encode(key.sign(signing.message('1.0', 'ab'))).decode()
        assert signing.verify('1.0', 'ab', sig, public) and not signing.verify('1.1', 'ab', sig, public)
        return 'Ed25519, chiave pubblica ' + ('presente' if signing.public_key() else 'non ancora creata')

    def engines_list():
        import engines
        return ', '.join(engines.ENGINES)

    def casing():
        from engines.casing import match_case
        out = match_case('Mod Settings Menu', 'menu delle impostazioni del mod')
        assert out == 'Menu delle Impostazioni del Mod', out
        return out

    def language():
        from singletons.config import config
        from singletons.interface import interface, system_language_code
        from utils.constants import APP_VERSION
        return (f'versione {APP_VERSION}, lingua in uso {interface.code} (Windows: {system_language_code() or "?"}, '
                f'scelta salvata: {config.value("interface", "language") or "automatica"})')

    def icons():
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from utils import icons as vector_icons
        for name in vector_icons.ICONS:
            image = vector_icons.pixmap(name, '#336699', 22)
            assert not image.isNull(), name
            assert image.toImage().pixelColor(image.width() // 2, image.height() // 2).alpha() >= 0
        # un'icona disegnata deve avere almeno un punto colorato
        image = vector_icons.pixmap('open', '#336699', 22).toImage()
        assert any(image.pixelColor(x, y).alpha() > 0 for x in range(image.width()) for y in range(image.height())), 'vuota'
        return f'{len(vector_icons.ICONS)} icone vettoriali'

    check('Versione e lingua', language)
    check('Icone vettoriali (QtSvg)', icons)

    def extra_robots():
        import resource_rc  # noqa: F401
        from PySide6.QtGui import QImage
        image = QImage(':/images/robots/lingo-3d.webp')              # serve il lettore WebP di Qt
        if image.isNull() or not image.hasAlphaChannel():
            raise RuntimeError('le immagini WebP non si leggono')
        return f'WebP trasparente {image.width()}x{image.height()}'
    check('Immagini degli assistenti', extra_robots)

    def qt_translation():
        from PySide6.QtCore import QCoreApplication
        from utils import qt_translations
        translator = qt_translations.install(QCoreApplication.instance(), 'it_IT')
        assert translator is not None, 'qtbase_it.qm non trovato'
        text = QCoreApplication.translate('QWidgetTextControl', 'Select All')
        assert text == 'Seleziona tutto', text
        return 'traduzioni di Qt incluse'

    check('Traduzioni di Qt (menu delle caselle)', qt_translation)
    check('Gestore credenziali (keyring)', keyring_roundtrip)
    check('SDK Claude (anthropic)', claude_sdk)
    check('Prompt da regole_it.yaml', prompt)
    check('Motori registrati', engines_list)
    check('Firma degli aggiornamenti', signature)
    check('Maiuscole', casing)

    with open(path, 'w', encoding='utf-8') as fp:
        fp.write('\n'.join(lines) + f'\n\n{"TUTTO OK" if not failures else f"{failures} PROVE FALLITE"}\n')
    return 1 if failures else 0
