# -*- coding: utf-8 -*-
"""Aggiorna le mie traduzioni, e controllo della cartella Mods."""

import hashlib
import os
import time

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

import engines
from engines import spending
from engines.ai_base import AiEngine, Completion
from packer.dbpf import DbpfPackage
from packer.resource import ResourceID
from packer.stbl import Stbl
from singletons.config import config
from singletons.state import app_state
from test_open_languages import CODICI
from test_protezioni import NO, SI, mondo  # noqa: F401
from utils import mod_scan as ms, mods_check as mc, translation_update as tu
from windows import translation_update_dialog as tud
from windows import mods_check_dialog as mcd

BASE = 0xAABBCCDDEEFF11
ALTRA = 0xAABBCCDDEEFF22
NON_TESTO = ResourceID(group=0, instance=5, type=0x545AC67A)


def pacchetto(path, tabelle, extra=None, quando=None):
    """tabelle: {(lingua, istanza): {id: testo}}"""
    os.makedirs(os.path.dirname(str(path)), exist_ok=True)
    with DbpfPackage.write(str(path)) as pkg:
        for (locale, base), strings in tabelle.items():
            rid = ResourceID(group=0x80000000, type=0x220557DA, instance=(CODICI[locale] << 56) | base)
            stbl = Stbl(rid)
            for sid, text in strings.items():
                stbl.add(sid, text)
            pkg.put(rid, stbl.binary)
        if extra:
            pkg.put(NON_TESTO, extra)
    if quando:
        os.utime(str(path), (quando, quando))
    return str(path)


def leggi(path, lingua='ITA_IT'):
    return ms.read_tables(str(path)).get(lingua, {})


def impronta(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


class Motore(AiEngine):
    name = 'finto'
    paid = True
    price = spending.Price(1.0, 1.0)
    chiesti = []

    @property
    def label(self):
        return 'Finto'

    @property
    def available(self):
        return True

    def complete(self, system_prompt, user_message):
        import json
        testi = json.loads(user_message[:user_message.rindex('}') + 1])
        Motore.chiesti += list(testi.values())
        return Completion(200, json.dumps({k: 'IT ' + v for k, v in testi.items()}), 1000, 1000)


@pytest.fixture
def casa(mondo, monkeypatch):
    app, _mod, tmp = mondo
    Motore.chiesti = []
    monkeypatch.setitem(engines.ENGINES, 'finto', Motore())
    monkeypatch.setattr(tud.recovery_module, 'FOLDER', str(tmp / 'recupero'))
    for modulo in (tud, mcd):
        monkeypatch.setattr(modulo.game_guard, 'game_running', lambda *a: False)
    config.set_value('api', 'engine', 'finto')
    risposte = {'domande': [], 'avvisi': [], 'si': True}

    def domanda(_p, _t, testo, *a):
        risposte['domande'].append(testo)
        return SI if risposte['si'] else NO

    monkeypatch.setattr(QMessageBox, 'question', domanda)
    for nome in ('information', 'warning'):
        monkeypatch.setattr(QMessageBox, nome, lambda _p, _t, testo, *a: risposte['avvisi'].append(testo))
    app_state.dictionaries_storage.loaded = True
    return app, tmp / 'Mods', risposte


def scansione(cartella):
    return ms.scan_folder(str(cartella), 'ENG_US', 'ITA_IT')


def attendi(app, finito, secondi=20):
    fine = time.time() + secondi
    while not finito():
        app.processEvents()
        time.sleep(0.01)
        assert time.time() < fine, 'non finisce'
    app.processEvents()


def aggiorna(app, cartella):
    d = tud.TranslationUpdateDialog(scansione(cartella))
    d.search()
    attendi(app, lambda: d.searcher is None)
    return d


def controlla(app, cartella):
    d = mcd.ModsCheckDialog(scansione(cartella), str(cartella))
    d.start()
    attendi(app, lambda: d.worker is None)
    return d


@pytest.fixture
def aggiornato(casa):
    """Un mod tradotto, poi cambiato dall'autore: 1 uguale, 2 cambiata, 3 nuova, 4 numero nuovo, 5 lasciata in inglese."""
    app, mods, risposte = casa
    mod = pacchetto(mods / 'Mod_1_40.package', {('ENG_US', BASE): {
        1: 'Hello', 2: 'Open the red door', 3: 'Close the window', 4: '100', 5: 'Bob Ross'}}, extra=b'tuning')
    trad = pacchetto(mods / '1_Mod_1_39_ITA_IT.package', {
        ('ITA_IT', BASE): {1: 'Ciao', 2: 'Apri la porta', 5: 'Bob Ross', 9: 'Riga vecchia'},
        ('ITA_IT', ALTRA): {1: 'Di un altro mod'}})
    app_state.dictionaries_storage.merge('Mod_1_39', {1: ('Hello', 'Ciao'), 2: ('Open the door', 'Apri la porta'),
                                                      5: ('Bob Ross', 'Bob Ross'), 9: ('Old', 'Riga vecchia')})
    return app, mods, risposte, mod, trad


def test_solo_le_righe_nuove_e_niente_scritto_prima_della_conferma(aggiornato):
    app, mods, risposte, mod, trad = aggiornato
    prima = impronta(mod), impronta(trad)
    d = aggiorna(app, mods)
    assert [os.path.basename(p.path) for p in d.plans] == ['Mod_1_40.package']
    tipi = {sid: r.kind for (_b, sid), r in d.plans[0].rows.items()}
    assert tipi == {1: tu.KEEP, 2: tu.CHANGED, 3: tu.NEW, 4: tu.COPY, 5: tu.COPY}
    d.translate()
    attendi(app, lambda: d.worker is None)
    assert sorted(Motore.chiesti) == ['Close the window', 'Open the red door']
    assert (impronta(mod), impronta(trad)) == prima and not os.path.exists(trad + '.backup')

    risposte['si'] = False
    d.save()
    assert (impronta(mod), impronta(trad)) == prima                     # detto di no: niente
    risposte['si'] = True
    d.save()
    assert impronta(mod) == prima[0]                                    # il mod non si tocca mai
    assert impronta(trad + '.backup') == prima[1]
    assert leggi(trad) == {BASE: {1: 'Ciao', 2: 'IT Open the red door', 3: 'IT Close the window', 4: '100', 5: 'Bob Ross',
                                  9: 'Riga vecchia'}, ALTRA: {1: 'Di un altro mod'}}
    voci = {v[0]: v[1:3] for v in app_state.dictionaries_storage.rows_of('Mod_1_40')}
    assert voci[2] == ['Open the red door', 'IT Open the red door'] and voci[1] == ['Hello', 'Ciao']
    assert not os.path.exists(d.pending.path) and d.plans == [] and not d.unsaved
    assert aggiorna(app, mods).plans == []                              # la volta dopo non c'e' piu' niente da fare
    d.close()


def test_i_dizionari_si_riusano_senza_chiamare_il_motore(aggiornato):
    app, mods, _r, _mod, trad = aggiornato
    app_state.dictionaries_storage.merge('Altro', {77: ('Close the window', 'Chiudi la finestra'),
                                                   78: ('Open the red door', 'Apri la porta rossa')})
    d = aggiorna(app, mods)
    assert d.open_texts() == [] and d.plans[0].count(tu.KNOWN) == 2 and not d.btn_translate.isEnabled()
    d.save()
    assert leggi(trad)[BASE][3] == 'Chiudi la finestra' and Motore.chiesti == []
    d.close()


def test_mod_sovrascritto_dall_aggiornamento_torna_tradotto_dal_dizionario(casa):
    app, mods, _r = casa
    mod = pacchetto(mods / 'Casa.package', {('ENG_US', BASE): {1: 'Hello', 2: 'Bye'}, ('ITA_IT', BASE): {1: 'Hello', 2: 'Bye'}})
    pacchetto(mods / 'Estraneo.package', {('ENG_US', ALTRA): {31: 'Never translated'}})
    app_state.dictionaries_storage.merge('Casa', {1: ('Hello', 'Ciao'), 2: ('Bye', 'Addio')})
    d = aggiorna(app, mods)
    assert [os.path.basename(p.path) for p in d.plans] == ['Casa.package']       # i mod mai tradotti non c'entrano
    prima = impronta(mod)
    d.save()
    nuovi = [n for n in os.listdir(mods) if 'ITA_IT' in n]
    assert len(nuovi) == 1 and leggi(mods / nuovi[0]) == {BASE: {1: 'Ciao', 2: 'Addio'}} and impronta(mod) == prima
    d.close()


def test_righe_non_tradotte_si_ripropongono(aggiornato):
    app, mods, _r, _mod, trad = aggiornato
    app_state.dictionaries_storage.merge('Altro', {77: ('Close the window', 'Chiudi la finestra')})
    d = aggiorna(app, mods)
    d.save()                                                            # la riga 2 non e' stata tradotta
    assert leggi(trad)[BASE][3] == 'Chiudi la finestra' and leggi(trad)[BASE][2] == 'Apri la porta'
    d.close()
    d = aggiorna(app, mods)
    assert d.open_texts() == ['Open the red door']
    d.close()


def test_tetto_di_spesa_ferma_e_il_pagato_non_si_perde(aggiornato, monkeypatch):
    app, mods, risposte, _mod, trad = aggiornato
    prima = impronta(trad)
    monkeypatch.setattr(tud, 'GROUP', 1)
    monkeypatch.setattr(spending.ai_config, 'budget_usd', lambda: 0.003)      # ogni richiesta costa 0,002
    d = aggiorna(app, mods)
    d.translate()
    attendi(app, lambda: d.worker is None)
    assert len(Motore.chiesti) == 1 and len(risposte['avvisi']) == 1 and impronta(trad) == prima
    risposte['si'] = False
    assert not d.close()                                                # righe non salvate: si chiede
    risposte['si'] = True
    assert d.close()
    d = aggiorna(app, mods)                                             # come dopo un'interruzione: la riga pagata c'e'
    assert len(d.open_texts()) == 1 and d.unsaved
    d.close()


def test_costo_rifiutato_non_parte(aggiornato, monkeypatch):
    app, mods, risposte, _mod, _trad = aggiornato
    monkeypatch.setattr(tud.spending_question, 'ASK_FROM', 0)
    risposte['si'] = False
    d = aggiorna(app, mods)
    d.translate()
    assert d.worker is None and Motore.chiesti == [] and len(risposte['domande']) == 1
    d.close()


def test_file_che_non_si_scrive_resta_com_era(aggiornato, monkeypatch):
    app, mods, risposte, _mod, trad = aggiornato
    prima = impronta(trad)
    d = aggiorna(app, mods)
    d.translate()
    attendi(app, lambda: d.worker is None)
    monkeypatch.setattr(tud.game_guard, 'file_locked', lambda p: True)
    d.save()
    assert impronta(trad) == prima and len(d.plans) == 1 and os.path.basename(trad) in risposte['avvisi'][-1]
    assert app_state.dictionaries_storage.rows_of('Mod_1_40') == [] and os.path.exists(d.pending.path)
    d.close()


def test_correzione_a_mano_e_mod_tolto_dalla_scelta(aggiornato):
    from PySide6.QtCore import Qt
    app, mods, _r, _mod, trad = aggiornato
    d = aggiorna(app, mods)
    riga = next(i for i in range(d.rows.rowCount()) if d.rows.item(i, 0).text() == 'Close the window')
    d.rows.item(riga, 1).setText('Chiudi\nla finestra')
    assert d.open_texts() == ['Open the red door'] and d.btn_save.isEnabled()
    d.table.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    assert not d.btn_save.isEnabled() and not d.btn_translate.isEnabled()
    d.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    d.save()
    assert leggi(trad)[BASE][3] == 'Chiudi\\nla finestra'
    d.close()


def test_mod_con_la_stessa_tabella_un_solo_file_nuovo(casa):
    app, mods, _risposte = casa
    for nome in ('Stivali', 'Gonna'):
        pacchetto(mods / f'{nome}.package', {('ENG_US', ALTRA): {1: 'Off-Line', 2: 'Shoes'}})
        app_state.dictionaries_storage.merge(nome, {1: ('Off-Line', 'Fuori rete'), 2: ('Shoes', 'Scarpe')})
    d = aggiorna(app, mods)
    assert {'Stivali.package', 'Gonna.package'} <= {os.path.basename(p.path) for p in d.plans}
    d.save()
    nuovi = [f for f in os.listdir(mods) if f.startswith('1_') and ('Stivali' in f or 'Gonna' in f)]
    assert len(nuovi) == 1 and leggi(mods / nuovi[0])[ALTRA] == {1: 'Fuori rete', 2: 'Scarpe'}
    assert not [f for f in controlla(app, mods).findings if f.kind == mc.DOUBLE]


def test_modifica_solo_di_forma_non_si_ritraduce():
    assert tu.same_words('I Am In Love', 'I am in love.') and tu.same_words('A  b!', 'a b')
    assert not tu.same_words('Hi {0.SimFirstName}', 'Hi {1.SimFirstName}')
    assert not tu.same_words('Open the door', 'Open the red door')
    assert not tu.same_words('Pay 1.5', 'Pay 15') and not tu.same_words('+5 fun', '-5 fun')
    assert not tu.same_words('In love?', 'In love.')


def test_poche_righe_uguali_all_originale_non_sono_un_allarme(casa):
    app, mods, _risposte = casa
    testi = {i: f'Text {i}' for i in range(30)}
    pacchetto(mods / 'Nomi.package', {('ENG_US', ALTRA): testi})
    pacchetto(mods / 'Nomi_ITA_IT.package', {('ITA_IT', ALTRA): {i: t if i < 3 else f'Testo {i}' for i, t in testi.items()}})
    assert not controlla(app, mods).findings


def test_voce_di_dizionario_senza_originale_vero_non_fa_ritradurre(casa):
    app, mods, _risposte = casa
    pacchetto(mods / 'Vecchio.package', {('ENG_US', ALTRA): {1: 'Fertilizer', 2: 'Garden'}})
    pacchetto(mods / 'Vecchio_ITA_IT.package', {('ITA_IT', ALTRA): {1: 'Fertilizzante', 2: 'Giardino'}})
    app_state.dictionaries_storage.merge('Vecchio', {1: ('Fertilizzante', 'Fertilizzante'), 2: ('Garden', 'Giardino')})
    assert not aggiorna(app, mods).plans


def test_nomi_di_due_versioni():
    assert tu.loose_name('Mod_1_39') == tu.loose_name('Mod v1.40b') == tu.loose_name('mod')
    assert tu.loose_name('Hair Blue') != tu.loose_name('Hair Red')


# --- controllo della cartella ---------------------------------------------------------------------------------------

@pytest.fixture
def disordine(casa):
    app, mods, risposte = casa
    ora = time.time()
    pacchetto(mods / 'Mod.package', {('ENG_US', BASE): {1: 'Hello', 2: 'Bye', 3: 'Open'}})
    pacchetto(mods / 'vecchie' / 'Mod_ITA_IT.package', {('ITA_IT', BASE): {1: 'Salve'}}, quando=ora - 9000)
    pacchetto(mods / '1_Mod_ITA_IT.package', {('ITA_IT', BASE): {1: 'Ciao', 2: 'Bye', 8: 'Tolta'}}, quando=ora)
    pacchetto(mods / 'Sparito_ITA_IT.package', {('ITA_IT', ALTRA): {1: 'Uno', 2: 'Due'}})
    return app, mods, risposte


def test_rapporto_doppie_rimaste_e_indietro_senza_toccare_nulla(disordine):
    app, mods, _r = disordine
    prima = {p: (impronta(p), os.path.getmtime(p)) for p in ms.find_packages(str(mods))}
    d = controlla(app, mods)
    trovati = {os.path.basename(f.path): f for f in d.findings}
    assert {n: f.kind for n, f in trovati.items()} == {
        'Mod_ITA_IT.package': mc.DOUBLE, 'Sparito_ITA_IT.package': mc.ORPHAN, '1_Mod_ITA_IT.package': mc.BEHIND}
    assert trovati['Mod_ITA_IT.package'].different == 1
    f = trovati['1_Mod_ITA_IT.package']
    assert (f.missing, f.english, f.obsolete) == (1, 1, 1)
    assert d.checked() == [] and not d.btn_move.isEnabled()             # sceglie l'utente
    assert 'Sparito_ITA_IT.package' in d.report()
    assert {p: (impronta(p), os.path.getmtime(p)) for p in ms.find_packages(str(mods))} == prima
    assert not os.path.exists(mc.copies_folder(str(mods)))
    d.close()


def test_spostare_fuori_da_mods_e_rimettere_a_posto(disordine):
    from PySide6.QtCore import Qt
    app, mods, risposte = disordine
    vecchio = str(mods / 'vecchie' / 'Mod_ITA_IT.package')
    prima = impronta(vecchio)
    d = controlla(app, mods)
    mosse = []
    d.files_moved.connect(lambda: mosse.append(1))
    d.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    risposte['si'] = False
    d.move_checked()
    assert os.path.exists(vecchio)
    risposte['si'] = True
    d.move_checked()
    attendi(app, lambda: d.worker is None)
    dove = mc.last_move(str(mods))
    assert not os.path.exists(vecchio) and mosse == [1] and os.path.dirname(os.path.dirname(dove)) == str(mods.parent)
    assert impronta(os.path.join(dove, 'vecchie', 'Mod_ITA_IT.package')) == prima
    assert mc.DOUBLE not in [f.kind for f in d.findings]
    d.put_back()
    attendi(app, lambda: d.worker is None)
    assert impronta(vecchio) == prima and mc.last_move(str(mods)) == ''
    assert mc.DOUBLE in [f.kind for f in d.findings]
    d.close()


def test_rimettere_non_copre_un_file_nuovo_e_non_esce_dalla_cartella(tmp_path):
    mods = tmp_path / 'Mods'
    f = pacchetto(mods / 'a_ITA_IT.package', {('ITA_IT', BASE): {1: 'Uno'}})
    dove, _m, _f = mc.move_away([f], str(mods))
    pacchetto(mods / 'a_ITA_IT.package', {('ITA_IT', BASE): {1: 'Nuovo'}})
    assert mc.put_back(dove, str(mods)) == ([], [(f, 'exists')]) and leggi(f)[BASE][1] == 'Nuovo'
    fuori = str(tmp_path / 'fuori.package')
    mc._write_list(dove, [['a_ITA_IT.package', fuori]])
    assert mc.put_back(dove, str(mods))[0] == [] and not os.path.exists(fuori)


def test_cartella_di_copia_mai_dentro_mods(tmp_path):
    base = str(tmp_path / 'Mods')
    assert mc.copies_folder(base) == mc.copies_folder(os.path.join(base, 'a', 'b')) == str(tmp_path / mc.COPY_FOLDER)


def test_un_file_che_contiene_anche_il_mod_non_si_sposta(casa):
    app, mods, _r = casa
    pacchetto(mods / 'Tutto_ITA_IT.package', {('ENG_US', BASE): {1: 'Hello'}, ('ITA_IT', BASE): {1: 'Ciao'}}, extra=b'x', quando=1e9)
    pacchetto(mods / 'Altro_ITA_IT.package', {('ITA_IT', BASE): {1: 'Ciao'}})
    d = controlla(app, mods)
    assert [(os.path.basename(f.path), f.kind, f.movable) for f in d.findings] == [('Tutto_ITA_IT.package', mc.DOUBLE, False)]
    d.move_checked()
    assert os.path.exists(mods / 'Tutto_ITA_IT.package')
    d.close()


def test_doppioni_identici_ne_segnala_uno_solo(casa):
    app, mods, _r = casa
    pacchetto(mods / 'Mod.package', {('ENG_US', BASE): {1: 'Hello'}})
    for nome in ('a_ITA_IT', 'b_ITA_IT', 'c_ITA_IT'):
        pacchetto(mods / f'{nome}.package', {('ITA_IT', BASE): {1: 'Ciao'}}, quando=1.7e9)
    d = controlla(app, mods)
    assert [f.kind for f in d.findings] == [mc.DOUBLE, mc.DOUBLE]        # uno dei tre resta sempre
    d.close()


def test_file_rovinato_non_ferma_il_controllo(disordine):
    app, mods, _r = disordine
    intero = (mods / '1_Mod_ITA_IT.package').read_bytes()
    (mods / 'Rotto_ITA_IT.package').write_bytes(intero[:-10])
    d = controlla(app, mods)
    assert len(d.findings) == 3 and [os.path.basename(p) for p in d.broken] == ['Rotto_ITA_IT.package']
    d.close()


def test_pulsanti_della_scansione_solo_con_un_elenco_completo(casa, monkeypatch, tmp_path):
    from windows import scan_dialog as sd
    app, mods, _r = casa
    for nome in ('CACHE_FILE', 'MARKS_FILE', 'LAST_FILE'):
        monkeypatch.setattr(sd, nome, str(tmp_path / nome))
    pacchetto(mods / 'Mod.package', {('ENG_US', BASE): {1: 'Hello'}})
    d = sd.ScanDialog()
    assert not d.btn_update.isEnabled() and not d.btn_check.isEnabled()
    d.cb_subfolders.setChecked(True)
    d.txt_folder.setText(str(mods))
    d.start_scan()
    assert not d.btn_check.isEnabled()
    attendi(app, d.btn_scan.isEnabled)
    assert d.btn_update.isEnabled() and d.btn_check.isEnabled()
    chiesti = []
    d.update_requested.connect(lambda r, p, solo: chiesti.append(len(r)))
    d.btn_update.click()
    assert chiesti == [1]
    d.cb_subfolders.setChecked(False)                                   # senza sottocartelle darebbe falsi allarmi
    d.start_scan()
    attendi(app, d.btn_scan.isEnabled)
    assert not d.btn_check.isEnabled() and not d.btn_update.isEnabled()
    d.on_done([], True)
    assert not d.btn_check.isEnabled()                                  # scansione fermata a meta': non si puo' giudicare
    d.close()


def riga(d, nome):
    return next(i for i, f in enumerate(d.findings) if os.path.basename(f.path) == nome)


def test_apri_e_aggiorna_dalla_finestra_del_controllo(disordine):
    app, mods, _r = disordine
    d = controlla(app, mods)
    assert not d.isModal() and not d.btn_open.isEnabled()                # nessuna riga scelta
    aperti, chiesti = [], []
    d.open_requested.connect(lambda p, t: aperti.append(([os.path.basename(x) for x in p], os.path.basename(t))))
    d.update_requested.connect(lambda p: chiesti.append([os.path.basename(x) for x in p]))
    d.btn_update.click()                                                 # senza scelta: tutte le righe da aggiornare
    d.table.selectRow(riga(d, '1_Mod_ITA_IT.package'))
    d.btn_open.click()
    d.table.cellDoubleClicked.emit(riga(d, '1_Mod_ITA_IT.package'), 2)
    d.btn_update.click()
    assert aperti == [(['Mod.package'], '1_Mod_ITA_IT.package')] * 2 and chiesti == [['Mod.package']] * 2
    d.table.selectRow(riga(d, 'Sparito_ITA_IT.package'))
    d.btn_open.click()
    assert aperti[-1] == (['Sparito_ITA_IT.package'], '')
    d.close()


def test_traduzione_unita_si_sceglie_quale_mod_aprire(casa, monkeypatch):
    app, mods, _r = casa
    pacchetto(mods / 'Uno.package', {('ENG_US', BASE): {1: 'Hello', 2: 'Open'}})
    pacchetto(mods / 'Due.package', {('ENG_US', ALTRA): {1: 'Hello', 2: 'Open', 3: 'Close'}})
    pacchetto(mods / 'uniti_ITA_IT.package', {('ITA_IT', BASE): {1: 'Ciao'}, ('ITA_IT', ALTRA): {1: 'Ciao'}})
    d = controlla(app, mods)
    aperti, voci = [], []
    d.open_requested.connect(lambda p, t: aperti.append([os.path.basename(x) for x in p]))
    monkeypatch.setattr(d, 'pick', lambda menu: voci.extend(a.text() for a in menu.actions()) or menu.actions()[0])
    d.table.selectRow(0)
    d.btn_open.click()
    assert voci[:2] == ['Due.package', 'Uno.package'] and aperti == [['Due.package']]      # prima chi ha piu' righe da fare
    monkeypatch.setattr(d, 'pick', lambda menu: None)
    d.btn_open.click()
    assert len(aperti) == 1                                              # menu chiuso senza scegliere
    d.close()


def test_righe_lasciate_uguali_per_scelta_non_contano(casa):
    app, mods, _r = casa
    testi = {i: f'Name {i}' for i in range(20)}
    pacchetto(mods / 'Nomi.package', {('ENG_US', ALTRA): testi})
    pacchetto(mods / 'Nomi_ITA_IT.package', {('ITA_IT', ALTRA): testi})
    assert controlla(app, mods).findings[0].english == 20
    app_state.dictionaries_storage.merge('Nomi', {i: (t, t) for i, t in testi.items()})
    assert not controlla(app, mods).findings


def test_aggiorna_solo_i_mod_scelti_anche_se_segnati(casa):
    app, mods, _r = casa
    for nome, base in (('Uno', BASE), ('Due', ALTRA)):
        pacchetto(mods / f'{nome}.package', {('ENG_US', base): {1: 'Hello', 2: 'Open'}})
        pacchetto(mods / f'{nome}_ITA_IT.package', {('ITA_IT', base): {1: 'Ciao'}})
    elenco = scansione(mods)
    uno = str(mods / 'Uno.package')
    elenco = [ms.ScanResult(r.path, ms.MARKED) if r.path == uno else r for r in elenco]
    d = tud.TranslationUpdateDialog(elenco, only=[uno])
    d.search()
    attendi(app, lambda: d.searcher is None)
    assert [p.path for p in d.plans] == [uno]
    d.close()


def test_aprire_un_mod_carica_la_traduzione_unita(casa):
    app, mods, _r = casa
    mod = pacchetto(mods / 'Uno.package', {('ENG_US', BASE): {1: 'Hello', 2: 'Open', 3: 'Close'}})
    app_state.dictionaries_storage.merge('Uno', {3: ('Close', 'Dal dizionario')})
    s = app_state.packages_storage
    s.load([mod], existing={BASE: {1: 'Ciao', 2: 'Open', 3: 'Dal file'}})
    assert {i.id: i.translate for i in s.items()} == {1: 'Ciao', 2: 'Open', 3: 'Dal dizionario'}
    assert not any(p.modified for p in s.packages)


def test_finestra_del_controllo_resta_aperta_e_si_aggiorna(disordine, monkeypatch, tmp_path):
    from windows import scan_dialog as sd
    app, mods, _r = disordine
    for nome in ('CACHE_FILE', 'MARKS_FILE', 'LAST_FILE'):
        monkeypatch.setattr(sd, nome, str(tmp_path / nome))
    s = sd.ScanDialog()
    s.cb_subfolders.setChecked(True)
    s.txt_folder.setText(str(mods))
    s.start_scan()
    attendi(app, s.btn_scan.isEnabled)
    s.btn_check.click()                                                  # non blocca: il codice prosegue subito
    c = s.check_window
    attendi(app, lambda: c.worker is None)
    assert c.isVisible() and len(c.findings) == 3
    c.table.selectRow(riga(c, '1_Mod_ITA_IT.package'))
    pacchetto(mods / '1_Mod_ITA_IT.package', {('ITA_IT', BASE): {1: 'Ciao', 2: 'Addio'}})      # salvato, manca ancora la 3
    s.refresh_after_save()
    attendi(app, lambda: s.btn_scan.isEnabled() and c.worker is None)
    f = c.findings[c.selected_rows()[0]]
    assert os.path.basename(f.path) == '1_Mod_ITA_IT.package' and (f.missing, f.english) == (1, 0)
    s.btn_check.click()
    assert s.check_window is c                                           # sempre la stessa finestra
    attendi(app, lambda: c.worker is None)
    s.close_check()
    assert not c.isVisible()
    s.close()


# --- codici interni e mod ignorati ---------------------------------------------------------------------------------

@pytest.mark.parametrize('testo, codice', [
    ('posturalpost_moduletwo_sub', True), ('45_HierarchyBed_Struggle_Sub', True), ('Darte77_Topf005HQ.package', True),
    ('autonomyHolderIndicator', True), ('https://www.patreon.com/vibamp', True), (' debug_idle ', True),
    ('Hello', False), ('Open_the door', False), ('{0.SimFirstName}_x', False), ('<b>a_b</b>', False), ('WooHoo', False),
    ('PlantSim', False), ('Matriarch/Patriarch', False), ('T-shirt', False), ('McDonald', False),
    ('Gender\\nMales', False), ('', False), (None, False)])
def test_riconosce_i_codici_interni(testo, codice):
    assert ms.is_code(testo) is codice


def test_i_codici_interni_non_si_contano_e_non_si_traducono(casa):
    app, mods, _r = casa
    solo = pacchetto(mods / 'Codici.package', {('ENG_US', ALTRA): {1: 'post_one_sub', 2: 'post_one_dom'}})
    mod = pacchetto(mods / 'Mod.package', {('ENG_US', BASE): {1: 'Hello', 2: 'post_two_sub', 3: 'post_two_dom', 4: 'Bye'}})
    prima = {r.path: r for r in scansione(mods)}
    assert prima[solo].status == ms.COMPLETE and prima[solo].to_do == 0
    assert prima[mod].status == ms.NOT_TRANSLATED and prima[mod].total == 2
    pacchetto(mods / '1_Mod_ITA_IT.package', {('ITA_IT', BASE): {1: 'Ciao', 2: 'Posa a due'}})      # una l'ha voluta tradurre
    dopo = {r.path: r for r in scansione(mods)}[mod]
    assert (dopo.total, dopo.translated, dopo.to_do) == (3, 2, 1)
    d = aggiorna(app, mods)
    assert [os.path.basename(p.path) for p in d.plans] == ['Mod.package'] and d.open_texts() == ['Bye']
    d.translate()
    attendi(app, lambda: d.worker is None)
    d.save()
    assert Motore.chiesti == ['Bye']
    assert leggi(mods / '1_Mod_ITA_IT.package')[BASE] == {1: 'Ciao', 2: 'Posa a due', 3: 'post_two_dom', 4: 'IT Bye'}
    assert controlla(app, mods).findings == []


def test_nome_dell_autore_di_animazioni_resta_com_e(casa):
    app, mods, _r = casa
    righe = {('ENG_US', BASE): {1: 'Quin', 2: 'pose_a_sub', 3: 'Hello'}}
    mod = pacchetto(mods / 'WW_Quin_BDSM_Animations.package', righe)
    altro = pacchetto(mods / 'Quin.package', {('ENG_US', ALTRA): {1: 'Quin'}})          # fuori da WW_ puo' essere una parola
    pacchetto(mods / 'WW_Quin_BDSM_Animations_ITA_IT.package', {('ITA_IT', BASE): {3: 'Ciao'}})
    stati = {r.path: r for r in scansione(mods)}
    assert stati[mod].status == ms.COMPLETE and stati[mod].to_do == 0 and stati[altro].status == ms.NOT_TRANSLATED
    assert not aggiorna(app, mods).plans and controlla(app, mods).findings == []


def test_memoria_lascia_i_codici_ma_rispetta_le_traduzioni_scelte():
    from engines import memory
    noti = {'pose_a_sub': ['Posa A']}
    t = memory.lookup(['pose_a_sub', 'pose_b_sub', 'Hello'], search=lambda s: noti.get(s, []), ready=lambda: True)
    assert t.hits == {'pose_a_sub': 'Posa A', 'pose_b_sub': 'pose_b_sub'} and t.to_translate == ['Hello'] and t.codes == 1
    t = memory.lookup(['pose_b_sub', 'Hello'], ready=lambda: False)
    assert t.to_translate == ['Hello'] and t.hits == {'pose_b_sub': 'pose_b_sub'}


def test_ignora_un_mod_e_rimettilo_in_elenco(disordine, monkeypatch, tmp_path):
    from windows import scan_dialog as sd
    app, mods, _r = disordine
    for nome in ('CACHE_FILE', 'MARKS_FILE', 'LAST_FILE'):
        monkeypatch.setattr(sd, nome, str(tmp_path / nome))
    s = sd.ScanDialog()
    s.cb_subfolders.setChecked(True)
    s.txt_folder.setText(str(mods))
    s.start_scan()
    attendi(app, s.btn_scan.isEnabled)
    s.btn_check.click()
    c = s.check_window
    pronto = lambda: s.btn_scan.isEnabled() and c.worker is None
    attendi(app, pronto)
    indietro = lambda: [f for f in c.findings if f.kind == mc.BEHIND]
    prima = len(c.findings)
    f = indietro()[0]
    mod = f.others[0]
    assert len(f.others) == 1 and c.btn_ignored.isHidden()
    c.table.selectRow(c.findings.index(f))
    c.btn_ignore.click()
    attendi(app, pronto)
    assert len(c.findings) == prima - 1 and f.path not in [x.path for x in indietro()]
    assert not c.btn_ignored.isHidden() and s.marks.is_ignored(mod)

    os.utime(mod, (time.time() + 50, time.time() + 50))                  # il mod cambia: resta ignorato, anche dopo il riavvio
    s.start_scan()
    attendi(app, pronto)
    assert s.result_for(mod).note == ms.IGNORED and ms.ScanMarks(sd.MARKS_FILE).is_marked(mod)
    d = tud.TranslationUpdateDialog(list(c.results))
    d.search()
    attendi(app, lambda: d.searcher is None)
    assert mod not in [p.path for p in d.plans]

    monkeypatch.setattr(c, 'pick', lambda menu: menu.actions()[0])
    c.btn_ignored.click()
    attendi(app, pronto)
    assert len(c.findings) == prima and not s.marks.is_marked(mod) and c.btn_ignored.isHidden()
    s.close_check()
    s.close()


def test_ignora_dalla_finestra_aggiorna(aggiornato):
    app, mods, _r, mod, _trad = aggiornato
    d = aggiorna(app, mods)
    chiesti = []
    d.ignore_requested.connect(lambda p, si: chiesti.append((p, si)))
    d.table.selectRow(0)
    d.btn_ignore.click()
    assert chiesti == [([mod], True)] and not d.plans and d.table.rowCount() == 0 and d.rows.rowCount() == 0


# --- casella "tutti / nessuno" ---------------------------------------------------------------------------------------

def test_casella_tutti_in_aggiorna(casa):
    from PySide6.QtCore import Qt
    app, mods, _r = casa
    for i, nome in enumerate(('Uno', 'Due', 'Tre')):
        pacchetto(mods / f'{nome}.package', {('ENG_US', BASE + i): {1: 'Hello', 2: f'Text number {nome}'}})
        pacchetto(mods / f'{nome}_ITA_IT.package', {('ITA_IT', BASE + i): {1: 'Ciao'}})
    d = aggiorna(app, mods)
    tutti = d.check_all
    app.processEvents()
    assert len(d.plans) == 3 and tutti.checkState() == Qt.CheckState.Checked
    d.table.item(1, 0).setCheckState(Qt.CheckState.Unchecked)
    app.processEvents()
    assert tutti.checkState() == Qt.CheckState.PartiallyChecked and len(d.chosen()) == 2
    tutti.click()                                                        # a meta': li prende tutti
    app.processEvents()
    assert tutti.checkState() == Qt.CheckState.Checked and len(d.chosen()) == 3 and '(3)' in d.btn_translate.text()
    tutti.click()
    app.processEvents()
    assert tutti.checkState() == Qt.CheckState.Unchecked and not d.chosen()
    assert '(0)' in d.btn_translate.text() and not d.btn_translate.isEnabled()


def test_casella_tutti_nel_controllo_avvisa_se_un_file_serve_ancora(disordine):
    from PySide6.QtCore import Qt
    app, mods, risposte = disordine
    c = controlla(app, mods)
    app.processEvents()
    assert c.check_all.checkState() == Qt.CheckState.Unchecked and not c.btn_move.isEnabled()
    c.check_all.click()
    app.processEvents()
    assert len(c.checked()) == len([f for f in c.findings if f.movable]) and c.btn_move.isEnabled()
    risposte['si'] = False
    c.move_checked()
    assert 'still in use' in risposte['domande'][-1] or 'servono ancora' in risposte['domande'][-1]
    c.check_all.click()
    assert not c.checked() and not c.btn_move.isEnabled()
