# -*- coding: utf-8 -*-

import os

from test_open_languages import crea
from utils import mod_scan as ms


def scan(p):
    return ms.scan_package(str(p), 'ENG_US', 'ITA_IT')


def test_senza_testi_non_si_elenca(tmp_path):
    p = tmp_path / 'cc.package'
    p.write_bytes(b'x' * 200)                       # non è un pacchetto valido: errore, non crash
    assert scan(p).status in (ms.ERROR, ms.NO_TEXT)


def test_non_tradotto(tmp_path):
    r = scan(crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello', 2: 'World'}}))
    assert r.status == ms.NOT_TRANSLATED and r.total == 2 and r.missing == 2 and r.percent == 0


def test_completo(tmp_path):
    r = scan(crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello', 2: 'World'}, 'ITA_IT': {1: 'Ciao', 2: 'Mondo'}}))
    assert r.status == ms.COMPLETE and r.percent == 100


def test_incompleto_righe_ancora_in_inglese(tmp_path):
    r = scan(crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello', 2: 'World'}, 'ITA_IT': {1: 'Ciao', 2: 'World'}}))
    assert r.status == ms.INCOMPLETE and r.untranslated == 1 and r.translated == 1 and r.percent == 50


def test_da_aggiornare_stringhe_nuove_nel_mod(tmp_path):
    r = scan(crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello', 2: 'New one'}, 'ITA_IT': {1: 'Ciao'}}))
    assert r.status == ms.OUTDATED and r.missing == 1 and r.to_do == 1


def test_da_aggiornare_stringhe_tolte_dal_mod(tmp_path):
    r = scan(crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello'}, 'ITA_IT': {1: 'Ciao', 9: 'Vecchia'}}))
    assert r.status == ms.OUTDATED and r.obsolete == 1


def test_nomi_numeri_e_segnaposto_uguali_non_contano_come_non_tradotti(tmp_path):
    src = {1: 'Hello', 2: 'SHUSHU', 3: '{0.String}', 4: '100', 5: '<b>OK</b>'}
    dst = {1: 'Ciao', 2: 'SHUSHU', 3: '{0.String}', 4: '100', 5: '<b>OK</b>'}
    r = scan(crea(tmp_path / 'a.package', {'ENG_US': src, 'ITA_IT': dst}))
    assert r.untranslated == 0 and r.status == ms.COMPLETE


def test_solo_destinazione_senza_originale(tmp_path):
    r = scan(crea(tmp_path / 'a.package', {'ITA_IT': {1: 'Ciao'}}))
    assert r.status == ms.COMPLETE and 'solo la lingua' in r.note


def test_originale_in_altra_lingua(tmp_path):
    r = scan(crea(tmp_path / 'a.package', {'FRE_FR': {1: 'Bonjour'}}))
    assert r.status == ms.NOT_TRANSLATED and r.source_used == 'FRE_FR' and r.note


def test_scansione_cartella_sottocartelle_cache_e_annulla(tmp_path):
    crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello'}})
    (tmp_path / 'sub').mkdir()
    crea(tmp_path / 'sub' / 'b.package', {'ENG_US': {1: 'Hi'}, 'ITA_IT': {1: 'Ciao'}})
    (tmp_path / 'sub' / 'altro.txt').write_text('x')

    assert len(ms.find_packages(str(tmp_path), True)) == 2
    assert len(ms.find_packages(str(tmp_path), False)) == 1

    cache_path = str(tmp_path / 'cache' / 'c.json')
    cache = ms.ScanCache(cache_path)
    visti = []
    res = ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT', True, cache, progress=lambda i, n, f: visti.append((i, n)))
    assert [r.status for r in res] == [ms.NOT_TRANSLATED, ms.COMPLETE] and visti == [(1, 2), (2, 2)]
    assert os.path.isfile(cache_path)

    # seconda volta: dalla cache, senza rileggere i pacchetti
    cache2 = ms.ScanCache(cache_path)
    chiamate = []
    orig = ms.scan_package
    ms.scan_package = lambda *a, **k: chiamate.append(a) or orig(*a, **k)
    try:
        res2 = ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT', True, cache2)
    finally:
        ms.scan_package = orig
    assert chiamate == [] and [r.status for r in res2] == [r.status for r in res]

    # file cambiato -> si rilegge; lingua diversa -> si rilegge
    assert ms.ScanCache(cache_path).get(res[0].path, 'ENG_US', 'FRE_FR') is None
    crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello', 2: 'More text here'}})
    assert ms.ScanCache(cache_path).get(res[0].path, 'ENG_US', 'ITA_IT') is None

    # annulla
    assert len(ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT', True, None, cancelled=lambda: True)) == 0


def test_visible_nasconde_senza_testi_e_completi():
    r = [ms.ScanResult('a', ms.NO_TEXT), ms.ScanResult('b', ms.COMPLETE), ms.ScanResult('c', ms.OUTDATED)]
    assert [x.path for x in ms.visible(r)] == ['c']
    assert [x.path for x in ms.visible(r, True)] == ['b', 'c']


def test_cartella_inesistente():
    assert ms.find_packages('') == [] and ms.find_packages('Z:/nonesiste') == []


def test_file_di_traduzione_del_programma_non_si_leggono_e_si_nascondono(tmp_path):
    crea(tmp_path / 'Mod.package', {'ENG_US': {1: 'Hello'}})
    crea(tmp_path / '1_Altro_ITA_IT.package', {'ITA_IT': {99: 'Ciao'}})
    crea(tmp_path / 'Altro_traduzione.package', {'ITA_IT': {98: 'Ciao'}})
    res = {os.path.basename(r.path): r for r in ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT')}
    assert res['1_Altro_ITA_IT.package'].status == ms.TRANSLATION_FILE
    assert res['Altro_traduzione.package'].status == ms.COMPLETE            # nessun modello: non e' riconosciuto
    res = {os.path.basename(r.path): r for r in
           ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT', patterns=ms.split_patterns(' _Traduzione ,;'))}
    assert res['Altro_traduzione.package'].status == ms.TRANSLATION_FILE
    nomi = [os.path.basename(r.path) for r in ms.visible(res.values(), True)]
    assert nomi == ['Mod.package']
    nomi = [os.path.basename(r.path) for r in ms.visible(res.values(), False, True)]
    assert sorted(nomi) == ['1_Altro_ITA_IT.package', 'Altro_traduzione.package', 'Mod.package']


def test_riconoscimento_nome():
    assert ms.is_translation_file('C:/m/!Mod_translate_merged_ITA_IT.package', 'ITA_IT')
    assert ms.is_translation_file('X_ita_it.package', 'ITA_IT')              # maiuscole indifferenti
    assert not ms.is_translation_file('Italiano.package', 'ITA_IT')
    assert not ms.is_translation_file('Mod.package', '')
    assert ms.split_patterns('') == []


def test_segnalazione_decade_se_il_file_cambia(tmp_path):
    p = crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello'}})
    marks_file = str(tmp_path / 'm' / 'marks.json')
    m = ms.ScanMarks(marks_file)
    assert not m.is_marked(p)
    m.mark(p)
    assert m.is_marked(p) and ms.ScanMarks(marks_file).is_marked(p)          # ricordata anche dopo la chiusura
    res = ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT', marks=m)
    assert res[0].status == ms.MARKED and ms.visible(res) == []              # fuori dall'elenco
    assert [r.path for r in ms.visible(res, False, True)] == [p]
    crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello', 2: 'An update'}})   # il mod si aggiorna
    assert not m.is_marked(p) and not ms.ScanMarks(marks_file).is_marked(p)
    res = ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT', marks=m)
    assert res[0].status == ms.NOT_TRANSLATED                                # torna in elenco
    m.mark(p)
    m.unmark(p)
    assert not m.is_marked(p) and m.count() == 0


def test_file_marcature_rovinato_non_blocca(tmp_path):
    f = tmp_path / 'marks.json'
    f.write_text('non e json', encoding='utf-8')
    assert not ms.ScanMarks(str(f)).is_marked(str(tmp_path / 'x.package'))
    assert not ms.ScanMarks(str(tmp_path / 'non_esiste.json')).is_marked('x')


def test_traduzione_in_un_file_a_parte_conta(tmp_path):
    orig = crea(tmp_path / 'Mod Bello.package', {'ENG_US': {1: 'Hello', 2: 'World', 3: 'Bye'}})
    assert scan(orig).status == ms.NOT_TRANSLATED
    crea(tmp_path / '1_Mod Bello_ITA_IT.package', {'ITA_IT': {1: 'Ciao', 2: 'Mondo'}})        # fatto dal programma
    assert [os.path.basename(x) for x in ms.find_companions(orig, 'ITA_IT')] == ['1_Mod Bello_ITA_IT.package']
    r = ms.scan_package(orig, 'ENG_US', 'ITA_IT', ms.find_companions(orig, 'ITA_IT'))
    assert r.status == ms.OUTDATED and r.translated == 2 and r.missing == 1 and r.companions
    crea(tmp_path / 'z_Mod Bello_ITA_IT.package', {'ITA_IT': {3: 'Ciao ciao'}})               # secondo file, altre righe
    r = ms.scan_package(orig, 'ENG_US', 'ITA_IT', ms.find_companions(orig, 'ITA_IT'))
    assert r.status == ms.COMPLETE and 'traduzione anche in' in r.note
    # nella scansione di cartella: l'originale esce dall'elenco, i file di traduzione restano nascosti
    res = ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT')
    assert ms.visible(res) == []
    # un altro mod con nome diverso non viene toccato
    altro = crea(tmp_path / 'Altro.package', {'ENG_US': {1: 'Hello'}})
    assert ms.find_companions(altro, 'ITA_IT') == []


def test_cache_si_rilegge_se_cambia_il_file_di_traduzione(tmp_path):
    orig = crea(tmp_path / 'Mod.package', {'ENG_US': {1: 'Hello', 2: 'World'}})
    cache = ms.ScanCache(str(tmp_path / 'c.json'))
    assert ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT', cache=cache)[0].status == ms.NOT_TRANSLATED
    crea(tmp_path / '1_Mod_ITA_IT.package', {'ITA_IT': {1: 'Ciao', 2: 'Mondo'}})
    res = {os.path.basename(r.path): r for r in ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT', cache=ms.ScanCache(str(tmp_path / 'c.json')))}
    assert res['Mod.package'].status == ms.COMPLETE


def test_chiave_di_nome():
    assert ms.translation_key('C:/x/1_Mod Bello_ITA_IT.package', 'ITA_IT') == 'mod bello'
    assert ms.translation_key('C:/x/z_Mod Bello_ita_it.package', 'ITA_IT') == 'mod bello'
    assert ms.translation_key('C:/x/Mod Bello.package', 'ITA_IT') == 'mod bello'


def test_traduzione_in_altra_cartella_e_con_altro_nome(tmp_path):
    """Come DeviousDesires: originale nella cartella principale, traduzione 'unita' in una sottocartella."""
    orig = crea(tmp_path / 'deviousdesires.package', {'ENG_US': {1: 'Hello', 2: 'World', 3: 'Bye'},
                                                       'ITA_IT': {1: 'Hello', 2: 'World', 3: 'Bye'}})    # ITA = copia dell'inglese
    sotto = tmp_path / 'WW_Cartella'
    sotto.mkdir()
    assert ms.scan_package(orig, 'ENG_US', 'ITA_IT').status == ms.NOT_TRANSLATED
    tr = crea(sotto / '1_deviousdesires_merged_DD_module_ITA_IT.package', {'ITA_IT': {1: 'Ciao', 2: 'Mondo', 3: 'Addio'}})
    index = ms.build_translation_index([tr], 'ITA_IT')
    r = ms.scan_package(orig, 'ENG_US', 'ITA_IT', index=index)
    assert r.status == ms.COMPLETE and r.translated == 3 and 'altri file di traduzione' in r.note
    # nella scansione di cartella, con cache: l'originale esce dall'elenco, e si riaggiorna se la traduzione cambia
    cache_path = str(tmp_path / 'c.json')
    res = ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT', cache=ms.ScanCache(cache_path))
    assert ms.visible(res) == []
    crea(sotto / '1_deviousdesires_merged_DD_module_ITA_IT.package', {'ITA_IT': {1: 'Ciao'}})          # ora ne ha solo una
    res = ms.scan_folder(str(tmp_path), 'ENG_US', 'ITA_IT', cache=ms.ScanCache(cache_path))
    vis = ms.visible(res)
    assert len(vis) == 1 and vis[0].translated == 1 and vis[0].status == ms.INCOMPLETE
