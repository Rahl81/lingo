# -*- coding: utf-8 -*-
"""Pronomi inglesi rimasti dentro i tag di genere: {M1.He}{F1.She} in una frase italiana."""

from engines import memory, obey, prompt, rules

EN = '{M1.He}{F1.She} is not there yet. Talk to {M1.him}{F1.her} first.'
MALE = '{M1.He}{F1.She} non è ancora lì. Parla con {M1.him}{F1.her} prima.'
BENE = '{M1.Lui}{F1.Lei} non è ancora lì. Prima parla con {M1.lui}{F1.lei}.'


def test_i_pronomi_inglesi_nei_tag_si_segnalano():
    problemi = obey.problems(EN, MALE, 'ITA_IT')
    assert len(problemi) == 1 and all(w in problemi[0] for w in ('He', 'She', 'him', 'her'))
    assert obey.problems(EN, BENE, 'ITA_IT') == []
    assert obey.english_in_tags(EN, MALE, 'ENG_US') == []
    assert [i.code for i in rules.check_text(EN, MALE, destination='ITA_IT')] == ['non_tradotta']
    assert rules.check_text(EN, BENE, destination='ITA_IT') == []


def test_il_dizionario_con_i_pronomi_inglesi_non_si_usa():
    def cerca(traduzione):
        return memory.lookup([EN], search=lambda t: [traduzione], ready=lambda: True)

    assert cerca(MALE).to_translate == [EN]
    assert cerca(BENE).hits == {EN: BENE}


def test_il_prompt_italiano_spiega_i_pronomi():
    italiano = prompt.build_system_prompt(source='ENG_US', destination='ITA_IT')
    assert '{M1.Lui}{F1.Lei}' in italiano
    assert '{M1.Lui}{F1.Lei}' not in prompt.build_system_prompt(source='ENG_US', destination='GER_DE')
