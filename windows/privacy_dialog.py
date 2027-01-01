# -*- coding: utf-8 -*-

"""Finestra "Informativa sulla privacy" (Aiuto > Informativa sulla privacy...).

Il testo deve dire il vero: se il programma comincia a contattare un servizio nuovo, va aggiornato qui
e in PRIVACY.md.
"""

from html import escape

from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QTextBrowser, QVBoxLayout

from singletons.interface import interface

# 'h' = titolo, 'p' = paragrafo, 'l' = voce di elenco
TEXT = (
    ('h', 'Privacy notice'),
    ('p', 'Last updated: 1 January 2027.'),
    ('h', 'In short'),
    ('p', 'The author of Lingo (Rahl81) does not collect, receive or store any data through the program. There is no account, no advertising, no statistics and no tracking. Some functions do need the internet: they are listed below.'),
    ('h', 'What stays on your computer'),
    ('p', 'Settings, dictionaries, translation memory, glossary, rules and logs are files on your computer. API keys and the proxy password are kept in the Windows Credential Manager. Logs can contain file paths, which may include your Windows user name: they are never sent automatically.'),
    ('p', 'While you work, a recovery copy of the rows you change is kept in the "recupero" folder on your computer. It is deleted when you close the program normally; if you refuse to recover it, after 14 days.'),
    ('h', 'When data leaves your computer'),
    ('l', 'Online translation (Google, MyMemory, DeepL or an online AI service you set up): the texts to translate are sent to that service, with your API key when it needs one. AI services also receive your translation rules and glossary terms. Do not translate texts containing personal data.'),
    ('l', 'Updates: when the program starts, at most once a day, it asks GitHub whether a new version exists. You can turn this off in Options. A new version is downloaded only if you agree.'),
    ('l', 'Community terms: they are downloaded from GitHub only when you press the button. Your own terms are shared only if you tick them and attach the file on GitHub yourself, where everyone can read them.'),
    ('l', 'Ollama: translation runs on your computer. Checking for Ollama updates, installing it or downloading models contacts GitHub and ollama.com, only when you ask.'),
    ('l', 'Links (Ko-fi, GitHub, Ollama, DeepSeek) and "Send to the project" open your web browser. What you upload or write there is up to you, and on GitHub it is public.'),
    ('p', 'These services receive your IP address and technical data, as any website does, and handle them under their own privacy policies. Some are outside the European Union (for example DeepSeek is in China).'),
    ('h', 'Donations'),
    ('p', 'Donations are voluntary and happen on Ko-fi, outside the program. Ko-fi and the payment service may show the author your name, email address and message: they are used only to manage the donation and to thank you.'),
    ('h', 'Your rights'),
    ('p', 'Under the GDPR (Regulation (EU) 2016/679) you may ask to access, correct or delete your personal data, restrict or object to its use, and you may complain to a supervisory authority (in Italy: Garante per la protezione dei dati personali, www.garanteprivacy.it).'),
    ('p', 'Contact: open a request on https://github.com/Rahl81/lingo/issues (it is public: do not write personal data there).'),
)


def privacy_html() -> str:
    out, in_list = [], False
    for kind, source in TEXT:
        text = escape(interface.text('Privacy', source))
        if (kind == 'l') != in_list:
            in_list = not in_list
            out.append('<ul>' if in_list else '</ul>')
        tag = {'h': 'h3', 'p': 'p', 'l': 'li'}[kind]
        out.append(f'<{tag}>{text}</{tag}>')
    if in_list:
        out.append('</ul>')
    return ''.join(out)


class PrivacyDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.resize(640, 560)

        layout = QVBoxLayout(self)
        self.browser = QTextBrowser(self)
        self.browser.setOpenExternalLinks(True)
        layout.addWidget(self.browser)

        buttons = QHBoxLayout()
        self.btn_ok = QPushButton(self)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self.close)
        buttons.addStretch()
        buttons.addWidget(self.btn_ok)
        layout.addLayout(buttons)

        self.retranslate()

    def retranslate(self):
        self.setWindowTitle(interface.text('Privacy', 'Privacy notice'))
        self.browser.setHtml(privacy_html())
        self.btn_ok.setText(interface.text('AboutDialog', 'OK'))
