# -*- coding: utf-8 -*-

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

from engines import glossary, prompt, rules
from engines.glossary import Entry


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / 'g.yaml')


def test_senza_file_nessuna_voce(path):
    assert glossary.load_user(path) == []


def test_salva_e_rilegge(path):
    glossary.save_user([Entry('Gold', 'Oro', 'esatte', 'moneta'), Entry('Wood', 'Legno')], path)
    voci = glossary.load_user(path)
    assert [(e.en, e.it, e.maiuscole, e.note) for e in voci] == [('Gold', 'Oro', 'esatte', 'moneta'), ('Wood', 'Legno', 'segue', '')]
    assert open(path, encoding='utf-8').read().startswith('# Glossario')


def test_voci_delle_regole_non_finiscono_nel_file_utente(path):
    glossary.save_user([Entry('Gold', 'Oro'), Entry('Slave', 'Schiavo', origin=glossary.ORIGIN_RULES)], path)
    assert [e.en for e in glossary.load_user(path)] == ['Gold']


def test_duplicati_e_vuoti_scartati(path):
    glossary.save_user([Entry('Gold', 'Oro'), Entry('gold', 'Altro'), Entry('', 'x')], path)
    assert [e.it for e in glossary.load_user(path)] == ['Oro']


def test_file_rotto_o_strano_non_blocca(path):
    for contenuto in ('{{{ non yaml', 'glossario: 5', '- 1\n- 2', ''):
        open(path, 'w', encoding='utf-8').write(contenuto)
        glossary._cache.clear()
        assert glossary.load_user(path) == []


def test_cache_si_aggiorna_se_il_file_cambia(path):
    glossary.save_user([Entry('Gold', 'Oro')], path)
    assert glossary.load_user(path)[0].it == 'Oro'
    glossary.save_user([Entry('Gold', 'Moneta d\'oro')], path)
    assert glossary.load_user(path)[0].it == "Moneta d'oro"


def test_utente_vince_sulle_regole(path):
    regole = {'glossario': [{'en': 'Slave', 'it': 'Schiavo'}, {'en': 'Pit', 'it': 'Fossa'}]}
    glossary.save_user([Entry('slave', 'Prigioniero')], path)
    unite = {e.en.lower(): e for e in glossary.merged(regole, path)}
    assert unite['slave'].it == 'Prigioniero' and unite['pit'].it == 'Fossa'


def test_voce_da_confermare_non_si_impone():
    assert not Entry('X', 'DA CONFERMARE').usable and not Entry('X', '').usable and Entry('X', 'Y').usable


def test_prompt_e_controllo_usano_il_glossario_utente(tmp_path, monkeypatch):
    from singletons.config import config
    p = str(tmp_path / 'u.yaml')
    config.set_value('glossary', 'file', p)
    glossary.save_user([Entry('Cursed Sword', 'Spada Maledetta', 'esatte')], p)
    assert 'Spada Maledetta' in prompt.build_system_prompt(source='ENG_US', destination='ITA_IT')
    problemi = rules.check_text('Take the Cursed Sword', 'Prendi la spada stregata', destination='ITA_IT')
    assert any(i.code == 'glossario' and 'Spada Maledetta' in i.message for i in problemi)
    assert not [i for i in rules.check_text('Take the Cursed Sword', 'Prendi la Spada Maledetta', destination='ITA_IT')
                if i.code == 'glossario']


@pytest.mark.nostre_regole
def test_finestra_modifica_e_salva(path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from windows.glossary_dialog import GlossaryDialog, COL_EN, COL_IT
    glossary.save_user([Entry('Gold', 'Oro')], path)
    dlg = GlossaryDialog(path=path)
    assert any(e.origin == glossary.ORIGIN_RULES for e in dlg.entries())      # le voci di regole_it.yaml si vedono
    dlg.add_row()
    riga = dlg.table.rowCount() - 1
    dlg.table.item(riga, COL_EN).setText('Silver')
    assert dlg.problem()                                                     # manca l'italiano
    dlg.table.item(riga, COL_IT).setText('Argento')
    assert dlg.problem() is None
    dlg.save()
    assert sorted(e.en for e in glossary.load_user(path)) == ['Gold', 'Silver']


def test_finestra_rifiuta_duplicati_e_non_rimuove_voci_delle_regole(path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from windows.glossary_dialog import GlossaryDialog, COL_EN, COL_IT
    dlg = GlossaryDialog(path=path)
    prima = dlg.table.rowCount()
    dlg.table.selectAll()
    dlg.remove_rows()
    assert dlg.table.rowCount() == prima                                     # voci grigie intoccabili
    for _ in range(2):
        dlg.add_row()
        r = dlg.table.rowCount() - 1
        dlg.table.item(r, COL_EN).setText('Same'); dlg.table.item(r, COL_IT).setText('Uguale')
    assert 'due volte' in (dlg.problem() or '') or 'twice' in (dlg.problem() or '')
