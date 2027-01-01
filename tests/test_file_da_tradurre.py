# -*- coding: utf-8 -*-
"""«Quali file devo tradurre?»: copie nelle altre lingue, file di testi separato, traduzioni già fatte."""

from storages.container import Container
from test_open_languages import crea
from test_script_ts4 import crea_script
from utils import translation_need as tn
from windows.needed_dialog import describe

TESTI = {1: 'Hello', 2: 'I want to see you again.'}


def test_basta_il_file_di_testi(tmp_path):
    main = crea(str(tmp_path / 'Mod.package'), {'ENG_US': TESTI, 'ITA_IT': TESTI, 'FRE_FR': TESTI})
    template = crea(str(tmp_path / 'Mod_Translation_TEMPLATE.package'), {'ENG_US': TESTI})
    old = crea(str(tmp_path / '1_Mod_ITA_IT.package'), {'ITA_IT': {1: 'Ciao'}})
    script = crea_script(str(tmp_path / 'Mod.ts4script'))
    report = tn.analyze([main, template, old, script])
    assert [(e.path, e.count) for e in report.needed] == [(template, 2)]
    assert report.covered == [main] and report.translations == [old] and report.different == 0
    assert report.scripts[0].copies == 1 and report.scripts[0].only == ['Pick up to %d things, §%d each.']
    assert 'Mod_Translation_TEMPLATE.package' in describe(report)
    assert Container(template).filename == 'Mod_Translation_IT'


def test_servono_tutti_e_due(tmp_path):
    main = crea(str(tmp_path / 'Mod.package'), {'ENG_US': {1: 'Hello', 2: 'Bye', 3: 'Open'}})
    other = crea(str(tmp_path / 'Extra.package'), {'ENG_US': {1: 'Hello', 9: 'New'}})
    (tmp_path / 'rotto.package').write_bytes(b'niente')
    report = tn.analyze(tn.files_in(str(tmp_path)))
    assert [(e.path, e.count) for e in report.needed] == [(main, 3), (other, 1)]
    assert len(report.unreadable) == 1


def test_la_finestra_risponde(tmp_path):
    from PySide6.QtWidgets import QApplication
    from windows.needed_dialog import NeededDialog
    app = QApplication.instance() or QApplication([])
    main = crea(str(tmp_path / 'Mod.package'), {'ENG_US': TESTI})
    dialog = NeededDialog()
    dialog.check([main])
    assert 'Mod.package' in dialog.result.toPlainText() and dialog.btn_open.isEnabled()
    dialog.deleteLater()
