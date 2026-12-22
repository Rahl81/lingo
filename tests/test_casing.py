# -*- coding: utf-8 -*-

import pytest

from engines.casing import match_case, is_title_case, is_all_caps
from singletons.config import config


@pytest.mark.parametrize('originale, tradotto, atteso', [
    ('Configure Mod Settings', 'Configurare le impostazioni del mod', 'Configurare le Impostazioni del Mod'),
    ('Mod Settings Menu', 'Menu delle impostazioni del mod', 'Menu delle Impostazioni del Mod'),
    ('Choose settings to modify.', 'scegli le impostazioni da modificare.', 'Scegli le impostazioni da modificare.'),
    ('No Mod Setting Menus have been registered.', 'non sono stati registrati menu.', 'Non sono stati registrati menu.'),
    ('WARNING: DO NOT SAVE', 'attenzione: non salvare', 'ATTENZIONE: NON SALVARE'),
    ('Settings', 'impostazioni', 'Impostazioni'),
    ('all lowercase text', 'testo tutto minuscolo', 'testo tutto minuscolo'),       # originale minuscolo: nulla da fare
    ('Turn On the Lights', "accendi la luce dell'ingresso", "Accendi la Luce dell'Ingresso"),
    ('Open the Door', 'apri e chiudi la porta', 'Apri e Chiudi la Porta'),
])
def test_casi_di_maiuscole(originale, tradotto, atteso):
    assert match_case(originale, tradotto) == atteso


def test_segnaposto_e_tag_non_si_toccano():
    assert match_case('{0.SimFirstName} Settings Menu', '{0.SimFirstName} menu delle impostazioni') == \
        '{0.SimFirstName} Menu delle Impostazioni'
    assert match_case('<b>Mod Settings</b> Menu', '<b>impostazioni del mod</b> menu') == \
        '<b>Impostazioni del Mod</b> Menu'
    assert match_case('Sim Name Tag', 'etichetta {M0.o}{F0.a} sim') == 'Etichetta {M0.o}{F0.a} Sim'
    assert match_case('SAVE ALL {0.Number}', 'salva tutto {0.Number}') == 'SALVA TUTTO {0.Number}'
    assert match_case('Line First\\nLine Second', 'riga prima\\nriga seconda') == 'Riga Prima\\nRiga Seconda'


def test_testo_che_inizia_con_segnaposto_non_cambia_la_regola_iniziale():
    assert match_case('{0.String} Settings', '{0.String} impostazioni') == '{0.String} impostazioni'
    assert match_case('Hello {0.Name}', 'ciao {0.Name}') == 'Ciao {0.Name}'


def test_rilevamento():
    assert is_title_case('Mod Settings Menu') and is_title_case('Turn on the Lights')
    assert not is_title_case('Settings') and not is_title_case('Mod settings menu')
    assert is_all_caps('WARNING') and not is_all_caps('OK') and not is_all_caps('Warning')


def test_altre_lingue_solo_iniziale_e_maiuscole_complete():
    assert match_case('Mod Settings Menu', 'menu de ajustes del mod', italian=False) == 'Menu De Ajustes Del Mod'
    assert match_case('Choose it', 'elige eso', italian=False) == 'Elige eso'


def test_si_puo_disattivare():
    config.set_value('translation', 'keep_case', False)
    try:
        assert match_case('Mod Settings Menu', 'menu delle impostazioni') == 'menu delle impostazioni'
    finally:
        config.set_value('translation', 'keep_case', True)


def test_vuoti_e_senza_lettere():
    assert match_case('', 'x') == 'x' and match_case('Hello', '') == '' and match_case('123 456', '789') == '789'
