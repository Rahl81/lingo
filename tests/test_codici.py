# -*- coding: utf-8 -*-
"""Codici tra graffe: quelli puri restano identici, quelli con parole si traducono senza perdere il codice."""

import pytest

from engines.placeholders import check_placeholders, extract_placeholders, insert_placeholders, repair_placeholders


@pytest.mark.parametrize('code', ['{0}', '{}', '{12}', '{SimFirstName}', '{frPossessive}', '{0SimFirstName}', '{0?}',
                                  '{overlay_cas_part.name}', '{0.SimFirstName}', '{M0.o}'])
def test_codice_puro_protetto(code):
    testo = f'Hello {code} now'
    protetto, presi = extract_placeholders(testo)
    assert presi == [code] and '{' not in protetto
    assert insert_placeholders(protetto, presi) == testo


@pytest.mark.parametrize('code', ['{0}', '{SimFirstName}', '{}'])
def test_codice_puro_perso_o_cambiato_viene_segnalato(code):
    assert check_placeholders(f'You have {code} left', 'Ti resta')
    assert not check_placeholders(f'You have {code} left', f'Ti resta {code}')


def test_codice_cambiato_dal_modello_si_ripara():
    assert repair_placeholders('Give {0} money', 'Dai {soldi} a tutti') == 'Dai {0} a tutti'


def test_forme_di_genere_senza_numero():
    originale = '{M.He}{F.She} left'
    assert extract_placeholders(originale)[1] == ['{M.He}', '{F.She}']
    assert not check_placeholders(originale, '{M.Lui}{F.Lei} se n\'è andat{M0.o}{F0.a}')
    assert not check_placeholders('{0M.he} left', 'è andato')


def test_codici_con_parole_si_traducono_ma_non_spariscono():
    originale = 'Eat {S.Potato} or {P.Potatoes}'
    assert extract_placeholders(originale)[1] == []                    # le parole vanno al traduttore
    assert not check_placeholders(originale, 'Mangia {S.Patata} o {P.Patate}')
    assert check_placeholders(originale, 'Mangia una patata o {P.Patate}')
    assert check_placeholders(originale, 'Mangia {S.Patata} o {Patate}')
