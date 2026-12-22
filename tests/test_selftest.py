# -*- coding: utf-8 -*-

import selftest


def test_autodiagnosi_passa(tmp_path):
    uscita = tmp_path / 'risultato.txt'
    assert selftest.run(str(uscita)) == 0
    testo = uscita.read_text(encoding='utf-8')
    assert 'TUTTO OK' in testo and 'ERRORE' not in testo
