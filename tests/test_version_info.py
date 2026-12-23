# -*- coding: utf-8 -*-

from tools.make_version_info import version_info


def test_informazioni_di_versione_dell_exe():
    testo = version_info('Lingo', '2.0.0')
    assert 'filevers=(2, 0, 0, 0)' in testo
    assert "StringStruct('CompanyName', 'Rahl81')" in testo
    assert "StringStruct('FileVersion', '2.0.0')" in testo
    compile(testo, 'version_info', 'eval')
