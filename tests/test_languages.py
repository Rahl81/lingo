# -*- coding: utf-8 -*-

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from singletons.config import config
from singletons.languages import languages


def test_ucraino_deepl_uk():
    assert languages.by_locale('UKR_UA').deepl == 'UK'


def test_cinese_deepl_e_google():
    assert languages.by_locale('CHS_CN').deepl == 'ZH-HANS'
    assert languages.by_locale('CHT_CN').deepl == 'ZH-HANT'
    assert languages.by_locale('CHS_CN').google == 'zh-CN'
    assert languages.by_locale('CHT_CN').google == 'zh-TW'


def test_nessuna_lingua_senza_codici():
    for locale in languages.locales:
        lang = languages.by_locale(locale)
        assert lang.google, locale
        assert lang.deepl, locale


def test_italiano_presente():
    ita = languages.by_locale('ITA_IT')
    assert (ita.google, ita.deepl) == ('it', 'IT')


def test_predefiniti_origine_inglese_destinazione_italiano():
    assert config.DEFAULTS['translation']['source'] == 'ENG_US'
    assert config.DEFAULTS['translation']['destination'] == 'ITA_IT'
