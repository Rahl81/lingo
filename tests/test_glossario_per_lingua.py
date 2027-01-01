# -*- coding: utf-8 -*-
"""Ogni termine del glossario ricorda la sua lingua; quelli senza (di prima) valgono per tutte."""

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from engines import data_transfer, glossary, obey, prompt
from engines.glossary import Entry
from singletons.config import config

QApplication.instance() or QApplication([])


@pytest.fixture
def path(tmp_path):
    p = str(tmp_path / 'g.yaml')
    config.set_value('glossary', 'file', p)
    config.set_value('translation', 'destination', 'ITA_IT')
    return p


def _voci(path):
    return sorted((e.en, e.it, e.lingua) for e in glossary.load_user(path))


def test_termine_italiano_non_si_impone_in_tedesco(path):
    glossary.save_user([Entry('Cursed Sword', 'Spada Maledetta', lingua='ITA')], path)
    assert obey.with_terms('Take the Cursed Sword', 'ITA_IT') == 'Take the Spada Maledetta'
    assert obey.with_terms('Take the Cursed Sword', 'GER_DE') == 'Take the Cursed Sword'
    assert 'Spada Maledetta' not in prompt.build_system_prompt(source='ENG_US', destination='GER_DE')
    assert 'Spada Maledetta' in prompt.build_system_prompt(source='ENG_US', destination='ITA_IT')


def test_termine_senza_lingua_vale_come_prima(path):
    open(path, 'w', encoding='utf-8').write('glossario:\n- {en: Gold, it: Oro}\n')
    for lingua in ('ITA_IT', 'GER_DE'):
        assert obey.with_terms('Gold', lingua) == 'Oro'
    glossary.save_user(glossary.load_user(path), path)
    assert 'lingua' not in open(path, encoding='utf-8').read().split('glossario:')[1]


def test_stesso_termine_in_due_lingue(path):
    glossary.save_user([Entry('Gold', 'Vecchio'), Entry('Gold', 'Oro', lingua='ITA'), Entry('gold', 'Gold!', lingua='GER')], path)
    assert len(glossary.load_user(path)) == 3
    assert obey.with_terms('Gold', 'ITA_IT') == 'Oro'            # quello della lingua vince su quello senza
    assert obey.with_terms('Gold', 'GER_DE') == 'Gold!'
    assert obey.with_terms('Gold', 'FRE_FR') == 'Vecchio'


def test_aggiungi_al_glossario_salva_la_lingua_e_non_tocca_le_altre(path):
    from windows import teach_dialog
    glossary.save_user([Entry('Gold', 'Oro', lingua='ITA')], path)
    config.set_value('translation', 'destination', 'GER_DE')
    teach_dialog.TeachDialog([SimpleNamespace(source='Gold', translate='Goldstück')], teach_dialog.GLOSSARY).save()
    assert _voci(path) == [('Gold', 'Goldstück', 'GER'), ('Gold', 'Oro', 'ITA')]


def test_finestra_glossario_nuove_voci_con_la_lingua(path):
    from windows.glossary_dialog import GlossaryDialog, COL_EN, COL_IT
    glossary.save_user([Entry('Gold', 'Oro'), Entry('Wood', 'Holz', lingua='GER')], path)
    dlg = GlossaryDialog(path=path)
    dlg.add_row()
    riga = dlg.table.rowCount() - 1
    dlg.table.item(riga, COL_EN).setText('Wood')
    dlg.table.item(riga, COL_IT).setText('Legno')
    assert dlg.problem() is None                       # lo stesso termine in un'altra lingua non è un doppione
    dlg.save()
    assert _voci(path) == [('Gold', 'Oro', ''), ('Wood', 'Holz', 'GER'), ('Wood', 'Legno', 'ITA')]


def _importa(tmp_path, path, testo, wins):
    report = data_transfer.Report()
    data_transfer._glossary(testo.encode('utf-8'), path, wins, report)
    return report


@pytest.mark.parametrize('wins, atteso', [(False, [('Gold', 'Oro', '')]), (True, [('Gold', 'Aurum', 'ITA')])])
def test_importa_voce_con_lingua_sopra_una_senza(tmp_path, path, wins, atteso):
    glossary.save_user([Entry('Gold', 'Oro')], path)
    _importa(tmp_path, path, 'glossario:\n- {en: Gold, it: Aurum, lingua: ITA}\n', wins)
    assert _voci(path) == atteso


def test_importa_altra_lingua_e_doppioni(tmp_path, path):
    glossary.save_user([Entry('Gold', 'Oro', lingua='ITA'), Entry('Wood', 'Legno')], path)
    _importa(tmp_path, path, 'glossario:\n- {en: Gold, it: Gold, lingua: GER}\n- {en: Wood, it: Legno, lingua: ITA}\n', False)
    assert _voci(path) == [('Gold', 'Gold', 'GER'), ('Gold', 'Oro', 'ITA'), ('Wood', 'Legno', '')]
