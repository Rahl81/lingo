# -*- coding: utf-8 -*-

import os
import glob
import locale
import xml.etree.ElementTree as ElementTree
from collections import namedtuple
from typing import List

from singletons.config import config


DEFAULT_LANGUAGE = 'en_US'   # se la lingua del sistema non è tra quelle disponibili


def system_language_code() -> str:
    """Lingua dell'interfaccia di Windows (es. 'it_IT'); stringa vuota se non si riesce a leggerla."""
    try:
        import ctypes
        return locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), '') or ''
    except Exception:
        return ''


def pick_language(codes: List[str], configured: str, system: str) -> str:
    """Lingua da usare: quella scelta dall'utente se esiste; altrimenti quella del sistema (esatta o della stessa
    famiglia, es. zh_CN -> zh_TW); altrimenti l'inglese."""
    if configured in codes:
        return configured
    if system in codes:
        return system
    family = [c for c in codes if system and c[:2].lower() == system[:2].lower()]
    if family:
        return family[0]
    return DEFAULT_LANGUAGE if DEFAULT_LANGUAGE in codes else (codes[0] if codes else '')


class Lang(namedtuple('Lang', 'code name items authors version')):

    def get(self, k: str, v: str) -> str:
        if k in self.items and v in self.items[k]:
            value = self.items[k][v]
            return value.strip() if value is not None else v.strip()
        return v.strip()


class Interface:

    def __init__(self) -> None:
        self.__languages = {}
        self.__current = None
        self.__load()

    def __load(self) -> None:
        files = glob.glob(os.path.join('./prefs/interface', '*.xml'))

        for f in files:
            with open(f, 'r', encoding='utf-8') as fp:
                content = fp.read()

            try:
                parser = ElementTree.XMLParser(encoding='utf-8')
                root = ElementTree.fromstring(content, parser=parser)
            except ElementTree.ParseError:
                continue

            code = root.get('language')
            name = root.get('name')
            authors = root.get('authors')
            version = root.get('version')

            if code and name:
                lang_items = {}

                for context in root.findall('context'):
                    key = context.get('name')
                    if key:
                        context_items = {}

                        for s in context.findall('string'):
                            source = s.find('source')
                            translation = s.find('translation')
                            if source is not None and translation is not None:
                                context_items[source.text] = translation.text

                        lang_items[key] = context_items

                self.__languages[code] = Lang(code, name, lang_items, authors, version)

        self.__languages = dict(sorted(self.__languages.items()))

        self.reload()

    def refresh(self) -> None:
        """Rilegge i file in prefs/interface: serve dopo aver creato o salvato una traduzione."""
        self.__load()

    @property
    def code(self) -> str:
        """Codice della lingua in uso (quella scelta, o quella del sistema se non ne è stata scelta una)."""
        return pick_language(list(self.__languages), config.value('interface', 'language') or '',
                             system_language_code())

    def reload(self) -> None:
        self.__current = self.__languages.get(self.code, None)

    def text(self, k: str, v: str) -> str:
        return self.__current.get(k, v) if isinstance(self.__current, Lang) else v

    @property
    def authors(self) -> str:
        return self.__current.authors if isinstance(self.__current, Lang) else None

    @property
    def version(self) -> str:
        return self.__current.version if isinstance(self.__current, Lang) else None

    @property
    def languages(self) -> List[Lang]:
        return list(self.__languages.values())

    @property
    def current_index(self) -> int:
        keys = list(self.__languages.keys())
        code = self.code
        return keys.index(code) if code in keys else 0


interface = Interface()
