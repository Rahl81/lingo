# -*- coding: utf-8 -*-

import os
import locale
import copy
import ctypes
import ctypes.wintypes
import xml.etree.ElementTree as ElementTree
from xml.dom import minidom
from typing import Union

from utils.constants import *
from utils.safe_write import replacing


def is_dark_theme():
    registry = ctypes.windll.advapi32
    hkey_current_user = 0x80000001
    sub_key = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Themes\Personalize'
    value_name = 'AppsUseLightTheme'

    hkey = ctypes.wintypes.HKEY()
    result = registry.RegOpenKeyExW(hkey_current_user, sub_key, 0, 0x20019, ctypes.byref(hkey))

    if result != 0:
        return False

    value = ctypes.wintypes.DWORD()
    value_length = ctypes.wintypes.DWORD(ctypes.sizeof(value))
    result = registry.RegQueryValueExW(hkey, value_name, 0, None, ctypes.byref(value), ctypes.byref(value_length))
    registry.RegCloseKey(hkey)

    if result != 0:
        return False

    return value.value == 0


# lingua di Windows -> lingua del gioco (inglese e lingue che il gioco non ha: la chiede la finestra di benvenuto)
GAME_LANGUAGES = {'cs': 'CZE_CZ', 'da': 'DAN_DK', 'nl': 'DUT_NL', 'fi': 'FIN_FI', 'fr': 'FRE_FR', 'de': 'GER_DE',
                  'it': 'ITA_IT', 'ja': 'JPN_JP', 'ko': 'KOR_KR', 'nb': 'NOR_NO', 'nn': 'NOR_NO', 'no': 'NOR_NO',
                  'pl': 'POL_PL', 'pt': 'POR_PT', 'ru': 'RUS_RU', 'es': 'SPA_ES', 'sv': 'SWE_SE', 'th': 'THA_TH',
                  'uk': 'UKR_UA', 'zh': 'CHS_CN'}


def system_locale() -> str:
    try:
        return locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), '') or ''
    except Exception:
        return ''


def destination_for(code: str, default: str = '') -> str:
    """Lingua del gioco per la lingua di Windows ('pt_BR' -> 'POR_BR'); vuota se non si capisce: la sceglie l'utente."""
    code = (code or '').replace('-', '_')
    if code.lower() == 'pt_br':
        return 'POR_BR'
    if code.lower() in ('zh_tw', 'zh_hk', 'zh_mo'):
        return 'CHT_CN'
    return GAME_LANGUAGES.get(code.split('_')[0].lower(), default)


class ConfigManager:

    DEFAULTS = {
        'interface': {
            'language': '',      # vuoto = automatica (lingua di Windows, altrimenti italiano)
            'theme': '',
            'icon': ''           # vuoto = Lingo (vedi utils/app_icons.py)
        },
        'dictionaries': {
            'gamepath': '',
            'dictpath': '',
            'strong': True
        },
        'save': {
            'backup': True,
            'backup_dir': '',        # cartella della copia di sicurezza alla chiusura ('' = spenta)
            'experemental': False
        },
        'group': {
            'original': True,
            'highbit': False,
            'lowbit': False
        },
        'template': {
            'conflict': '1_{name}_{lang_d}',
            'non_conflict': 'z_{name}_{lang_d}'
        },
        'translation': {
            'source': 'ENG_US',
            'destination': 'ITA_IT',
            'asked': False,      # le lingue sono gia' state chieste (windows/welcome_dialog.py)
            'keep_case': True,   # la traduzione automatica rispetta le maiuscole dell'originale
            'auto_validate': True,   # True: la traduzione automatica convalida subito le righe (come nel programma originale)
            'skip_dictionaries': False,   # True: la traduzione automatica non guarda i dizionari (si traduce da zero)
            'ignore_existing': False   # True: la traduzione già presente nel mod non viene caricata (si riparte dall'originale)
        },
        'memory': {
            'choices_file': ''   # vuoto = scelte_traduzioni.yaml accanto al programma
        },
        'glossary': {
            'file': ''   # vuoto = glossario_utente.yaml accanto al programma; si può puntare a una cartella sincronizzata
        },
        'scan': {
            'folder': '',          # cartella dei mod da scansionare (vuoto = quella di serie di The Sims 4, se c'è)
            'subfolders': True,    # includere le sottocartelle
            'ignore_patterns': '', # altri pezzi di nome da trattare come "file di traduzione" (separati da virgola)
            'asked': False,        # la proposta al primo avvio è già stata fatta
            'on_start': True       # schermata di avvio con la scansione della cartella dei mod
        },
        'proxy': {
            'mode': 'auto',
            'url': ''
        },
        'ai': {
            'budget': '5.00',
            'fallback': ''
        },
        'ai_openai': {
            'preset': 'deepseek',
            'base_url': 'https://api.deepseek.com',
            'model': 'deepseek-flash',
            'price_in': '0',       # dollari per milione di token, se il programma non conosce il modello (0 = non detto)
            'price_out': '0'
        },
        'ai_claude': {
            'model': 'claude-sonnet-5-5'
        },
        'api': {
            'engine': '',
            'deepl_key': ''
        },
        'view': {
            'id': True,
            'instance': False,
            'group': False,
            'source': True,
            'comment': False,
            'colorbar': True,
            'sidebar_wide': True,    # barra laterale con le scritte: chi è nuovo le vede, e la può restringere
            'menubar_shown': False,  # barra dei menu in alto (File, Traduzione...): nascosta, c'e' il pulsante Menu
            'script_guide': False,   # la guida breve sugli script e' gia' stata mostrata
            'focus': False,      # vista focus: una frase alla volta accanto all'elenco
            'numeration': NUMERATION_STANDART
        },
        'update': {
            'check': True,           # all'avvio controlla se c'e' una versione nuova (al massimo una volta al giorno)
            'last': '',              # data dell'ultimo controllo riuscito
            'popup': True,           # mostra la finestra della versione nuova a ogni avvio
            'available': ''          # versione nuova trovata e non ancora installata (colora il pulsante)
        },
        'assistant': {
            'shown': True,           # il robottino Lingo e' visibile
            'place': 'room',         # 'room' = nella sua stanza a destra, 'free' = in giro per la finestra
            'room': 'library',       # lo sfondo della stanza (widgets/room.py) o il nome di un'immagine in 'stanze'
            'holidays': True,        # nei giorni di festa la stanza cambia da sola (engines/holidays.py)
            'holiday_skip': '',      # festa durante la quale l'utente ha scelto un altro sfondo
            'model': '',             # l'assistente scelto (engines/robots.py); vuoto = il Lingo di base
            'size': 'large',         # grandezza degli assistenti di immagini: normal, large, huge (widgets/assistant.py)
            'still': False,          # resta fermo invece di girare
            'donations': True,       # ogni tanto Lingo ricorda che si puo' offrire un caffe'
            'quiet': False,          # non parla da solo
            'met': False,            # ha gia' fatto la presentazione
            'first_mod': False,      # la guida "il primo mod in 3 passi" e' gia' stata fatta o saltata
            'x': -1,                 # dove l'utente l'ha lasciato (-1 = posto di partenza)
            'y': -1
        },
        'temporary': {
            'directory': os.path.abspath(os.path.expanduser('~/Documents'))
        }
    }

    def __init__(self) -> None:
        self.__config_file = './prefs/config.xml'
        self.__config = copy.deepcopy(self.DEFAULTS)   # copia profonda: DEFAULTS non va mai modificato
        self.__load()

    def __load(self) -> None:
        try:
            self.__update_defaults_from_file()
        except (ElementTree.ParseError, FileNotFoundError) as e:
            # primo avvio: il programma parte in inglese, la lingua di destinazione si propone da quella di Windows
            self.__config['interface']['language'] = 'en_US'
            self.__config['translation']['destination'] = destination_for(system_locale())
            self.save()

    def save(self) -> None:
        root = ElementTree.Element('config')
        for section, options in self.__config.items():
            section_element = ElementTree.SubElement(root, section)
            for option, value in options.items():
                option_element = ElementTree.SubElement(section_element, option)
                option_element.text = self.__convert_to_str(value)

        rough = ElementTree.tostring(root, encoding='utf-8').decode('utf-8')
        reparsed = minidom.parseString(rough)
        prettyxml = reparsed.toprettyxml(indent='  ', encoding='utf-8')

        with replacing(self.__config_file) as tmp:          # se si interrompe, restano le impostazioni di prima
            with open(tmp, 'wb') as fp:
                fp.write(prettyxml)

    def value(self, section: str, option: str) -> Union[str, int, bool, None]:
        return self.__config.get(section, {}).get(option)

    def set_value(self, section: str, option: str, value: Union[str, int, bool]) -> None:
        if section not in self.__config:
            self.__config[section] = {}
        self.__config[section][option] = value

    def __update_defaults_from_file(self) -> None:
        tree = ElementTree.parse(self.__config_file)
        root = tree.getroot()
        for section in root:
            section_name = section.tag
            for option in section:
                option_name = option.tag
                option_value = self.__convert_value(option.text)
                if section_name not in self.__config:
                    self.__config[section_name] = {}
                self.__config[section_name][option_name] = option_value

    @staticmethod
    def __convert_value(value: str) -> Union[str, int, bool, None]:
        if value is None:
            return ''
        if value.lower() in ['true', 'false']:
            return value.lower() == 'true'
        try:
            return int(value)
        except ValueError:
            return value
    
    @staticmethod
    def __convert_to_str(value: Union[str, int, bool]) -> str:
        if isinstance(value, bool):
            return 'true' if value else 'false'
        return str(value)

    @property
    def palette_name(self):
        """Nome del tema scelto ('light', 'dark', 'plumbob'..., oppure 'auto' = segue Windows)."""
        name = self.value('interface', 'theme')
        if name:
            return name
        name = 'dark' if is_dark_theme() else 'light'
        self.set_value('interface', 'theme', name)
        return name

    @property
    def theme_name(self):
        """Famiglia del tema ('dark' o 'light'): decide le immagini di spunte e frecce."""
        from themes.palettes import resolve
        return resolve(self.palette_name).BASE

    def is_dark_theme(self):
        return self.theme_name == 'dark'


config = ConfigManager()
