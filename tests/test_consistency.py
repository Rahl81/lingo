# -*- coding: utf-8 -*-

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from packer import Packer

from engines import consistency, memory


def scrivi_dct(cartella, nome, coppie):
    f = Packer(b'', mode='w')
    f.put_raw_bytes(b'DCT')
    f.put_byte(4)
    f.put_json([[i, s, t, ''] for i, (s, t) in enumerate(coppie)])
    with open(os.path.join(str(cartella), nome + '.dct'), 'w+b') as fp:
        fp.write(f.get_content())


@pytest.fixture
def cartella(tmp_path):
    scrivi_dct(tmp_path, 'mod_a', [('Slave', 'Schiavo'), ('Gold', 'Oro'), ('Same', 'Same'), ('Empty', '')])
    scrivi_dct(tmp_path, 'mod_b', [('Slave', 'Schiavo'), ('Gold', 'Moneta')])
    scrivi_dct(tmp_path, 'mod_c', [('Slave', 'Prigioniero'), ('Gold', 'Oro'), ('Gold', 'Oro')])
    open(tmp_path / 'rotto.dct', 'wb').write(b'non e un dizionario')
    return str(tmp_path)


def test_trova_le_incoerenze_e_conta_i_dizionari(cartella):
    trovate = consistency.scan(cartella)
    per_testo = {i.source: i for i in trovate}
    assert set(per_testo) == {'Slave', 'Gold'}                        # Same/Empty non contano
    assert per_testo['Slave'].variants == {'Schiavo': ['mod_a', 'mod_b'], 'Prigioniero': ['mod_c']}
    assert per_testo['Gold'].variants == {'Oro': ['mod_a', 'mod_c'], 'Moneta': ['mod_b']}   # mod_c due volte: conta una
    assert per_testo['Slave'].most_used() == 'Schiavo'
    assert trovate[0].uses >= trovate[-1].uses


def test_file_rotto_non_blocca_e_cartella_vuota(cartella, tmp_path):
    assert consistency.read_dct(os.path.join(cartella, 'rotto.dct')) == []
    assert consistency.scan(str(tmp_path / 'non_esiste')) == []


def test_avanzamento_e_annulla(cartella):
    passi = []
    consistency.scan(cartella, on_progress=lambda a, b: passi.append((a, b)))
    assert passi[-1] == (4, 4)
    assert consistency.scan(cartella, should_stop=lambda: True) == []


def test_scelte_salvate_e_rilette(tmp_path):
    p = str(tmp_path / 's.yaml')
    assert consistency.load_choices(p) == {}
    consistency.save_choices({'Slave': 'Schiavo', 'Riga\\nDue': 'Linea\\nDue'}, p)
    assert consistency.load_choices(p) == {'Slave': 'Schiavo', 'Riga\\nDue': 'Linea\\nDue'}
    for contenuto in ('{{{ no', 'scelte: 5', ''):
        open(p, 'w', encoding='utf-8').write(contenuto)
        consistency._cache.clear()
        assert consistency.load_choices(p) == {}


def test_scelta_usata_dalla_ricerca(tmp_path):
    from singletons.config import config
    p = str(tmp_path / 's.yaml')
    config.set_value('memory', 'choices_file', p)
    assert consistency.apply_choice('Slave', ['Schiavo', 'Prigioniero']) == ['Schiavo', 'Prigioniero']
    consistency.save_choices({'Slave': 'Prigioniero'}, p)
    assert consistency.apply_choice('Slave', ['Schiavo', 'Prigioniero']) == ['Prigioniero']
    assert consistency.apply_choice('Slave', ['Schiavo']) == ['Schiavo']      # scelta non più tra quelle note: si ignora


def test_la_memoria_non_segnala_piu_ambiguita_dopo_la_scelta(tmp_path):
    from singletons.config import config
    p = str(tmp_path / 's.yaml')
    config.set_value('memory', 'choices_file', p)
    note = {'Slave': ['Schiavo', 'Prigioniero']}
    cerca = lambda t: consistency.apply_choice(t, note.get(t, []))
    prima = memory.lookup(['Slave'], search=cerca, ready=lambda: True)
    assert prima.ambiguous == {'Slave'}
    consistency.save_choices({'Slave': 'Prigioniero'}, p)
    dopo = memory.lookup(['Slave'], search=cerca, ready=lambda: True)
    assert dopo.hits == {'Slave': 'Prigioniero'} and not dopo.ambiguous


def test_finestra_scelta_e_salvataggio(cartella, tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from windows.consistency_dialog import ConsistencyDialog
    scelte = str(tmp_path / 'scelte.yaml')
    dlg = ConsistencyDialog(directory=cartella, choices_path=scelte)
    dlg.run_scan()
    assert dlg.table.rowCount() == 2
    dlg.table.selectRow(0)
    dlg.variants.selectRow(0)
    sorgente = dlg.current().source
    dlg.choose_selected()
    assert dlg.table.item(0, 3).text() != ''
    dlg.save()
    assert sorgente in consistency.load_choices(scelte)
