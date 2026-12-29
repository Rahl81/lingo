# -*- coding: utf-8 -*-

import json

import pytest

from engines import http, review
from engines.ai_base import AiEngine, Completion, parse_json_object


class Revisore(AiEngine):
    name = 'RevisoreFinto'
    ricopia = True

    def __init__(self, funzione):
        self.funzione = funzione
        self.chiamate = []
        self.sistemi = []

    def complete(self, system_prompt, user_message):
        inviati = json.loads(user_message)
        self.chiamate.append(inviati)
        self.sistemi.append(system_prompt)
        risposta = self.funzione(inviati)
        if self.ricopia and (dati := parse_json_object(risposta.text)):      # un modello ubbidiente ricopia l'originale
            for k, v in dati.items():
                if isinstance(v, dict) and k in inviati:
                    v.setdefault('source', inviati[k]['source'])
            risposta = risposta._replace(text=json.dumps(dati, ensure_ascii=False))
        return risposta


def risposta(corpo, finish='stop'):
    return Completion(200, json.dumps(corpo, ensure_ascii=False), 10, 20, finish)


@pytest.mark.nostre_regole
def test_prompt_di_revisione_ha_regole_glossario_e_formato():
    p = review.review_prompt()
    assert 'proofreader' in p and 'MANDATORY GLOSSARY' in p and '"reason"' in p
    assert p.count('OUTPUT FORMAT') == 1 and 'only the JSON' not in p
    assert 'Reply with ONLY a JSON object that has exactly the same keys, with the translated texts' not in p


def test_proposte_invariate_e_motivi():
    def f(inviati):
        return risposta({'1': {'translation': 'Ciao {0.Name}!', 'reason': ''},
                         '2': {'translation': 'Sei {M0.stanco}{F0.stanca}', 'reason': 'tag di genere mancanti'},
                         '3': {'translation': 'Tre corretto', 'reason': ''}})
    e = Revisore(f)
    coppie = [('Hello {0.Name}!', 'Ciao {0.Name}!'), ('You are tired', 'Sei stanco'), ('Three', 'Tre')]
    r = review.review_pairs(e, coppie)
    assert r.unchanged == 1
    assert [(p.source, p.proposed, p.reason) for p in r.proposals] == [
        ('You are tired', 'Sei {M0.stanco}{F0.stanca}', 'tag di genere mancanti'), ('Three', 'Tre corretto', '')]
    assert e.chiamate[0]['1'] == {'source': 'Hello {0.Name}!', 'translation': 'Ciao {0.Name}!'}
    assert 'proofreader' in e.sistemi[0]


def test_proposta_con_segnaposto_alterati_scartata():
    e = Revisore(lambda i: risposta({'1': {'translation': 'Salve', 'reason': 'x'}}))      # {0.Name} sparito
    r = review.review_pairs(e, [('Hello {0.Name}', 'Ciao {0.Name}')])
    assert r.proposals == [] and 'segnaposto' in list(r.failed.values())[0]


def test_segnaposto_scambiato_viene_ripristinato_prima_di_giudicare():
    e = Revisore(lambda i: risposta({'1': {'translation': 'Ciao {0.Nome}', 'reason': 'x'}}))
    r = review.review_pairs(e, [('Hello {0.Name}', 'Ciao {0.Name}')])
    assert r.proposals == [] and r.unchanged == 1


def test_rifiuto_testuale_non_e_una_proposta():
    e = Revisore(lambda i: risposta({'1': {'translation': 'Mi dispiace, non posso aiutarti con questo.'}}))
    r = review.review_pairs(e, [('Hello', 'Ciao')])
    assert r.proposals == [] and r.refused == 1


def test_gruppo_rifiutato_si_divide_e_isola_la_riga():
    def f(inviati):
        if any('Slut' in v['source'] for v in inviati.values()):
            return Completion(200, '', 1, 0, 'refusal')
        return risposta({k: {'translation': v['translation'] + '!', 'reason': 'x'} for k, v in inviati.items()})
    e = Revisore(f)
    coppie = [('One', 'Uno'), ('Two', 'Due'), ('Slut', 'Puttana'), ('Four', 'Quattro')]
    r = review.review_pairs(e, coppie)
    assert sorted(p.source for p in r.proposals) == ['Four', 'One', 'Two']
    assert r.refused == 1 and r.failed[('Slut', 'Puttana')] == 'rifiutata dal servizio'


def test_json_illeggibile_si_divide_poi_si_arrende():
    e = Revisore(lambda i: Completion(200, 'non json', 1, 1, 'stop'))
    r = review.review_pairs(e, [('A', 'a'), ('B', 'b')])
    assert r.proposals == [] and len(r.failed) == 2


def test_errore_del_servizio_ferma_tutto():
    e = Revisore(lambda i: Completion(401, 'Chiave non valida', 0, 0, ''))
    r = review.review_pairs(e, [('A', 'a'), ('B', 'b')])
    assert r.error == 'Chiave non valida' and r.status_code == 401 and len(r.failed) == 2 and r.calls == 1


def test_stop_dell_utente():
    e = Revisore(lambda i: risposta({}))
    r = review.review_pairs(e, [('A', 'a')], should_stop=lambda: 'Fermata.')
    assert r.stopped == 'Fermata.' and e.chiamate == []


def test_righe_vuote_o_doppie_non_si_mandano():
    e = Revisore(lambda i: risposta({'1': {'translation': 'a', 'reason': ''}}))
    r = review.review_pairs(e, [('A', 'a'), ('A', 'a'), ('', 'x'), ('B', ' ')])
    assert len(e.chiamate) == 1 and list(e.chiamate[0]) == ['1'] and r.unchanged == 1


def test_gruppi_rispettano_i_limiti():
    coppie = [(f's{i}', f't{i}') for i in range(95)]
    gruppi = review.make_groups(coppie, max_pairs=40)
    assert [len(g) for g in gruppi] == [40, 40, 15]
    assert len(review.make_groups([('x' * 100, 'y' * 100)] * 3, max_chars=250)) == 3


def test_tag_di_genere_aggiunti_non_sono_segnaposto_in_piu():
    e = Revisore(lambda i: risposta({'1': {'translation': 'Sei stanc{M0.o}{F0.a}', 'reason': 'genere'}}))
    r = review.review_pairs(e, [('You are tired', 'Sei stanco')])
    assert len(r.proposals) == 1


# --- finestra
from test_wiring import FakeStorage, FakeTable, record as _record, qapp  # noqa: E402,F401
from singletons.state import app_state  # noqa: E402
from utils.constants import FLAG_TRANSLATED, FLAG_VALIDATED, FLAG_PROGRESS  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402


class IaRevisore(Revisore):
    available = True

    def __init__(self):
        super().__init__(lambda inviati: risposta({k: {'translation': v['translation'] + ' (rivista)', 'reason': 'prova'}
                                                   for k, v in inviati.items()}))


def riga(source, translate, flag=FLAG_TRANSLATED):
    r = _record(source, flag)
    r.translate = translate
    return r


def prepara(monkeypatch, righe):
    import engines
    ia = IaRevisore()
    monkeypatch.setitem(engines.ENGINES, 'revisore', ia)
    monkeypatch.setattr(app_state, 'packages_storage', FakeStorage(righe), raising=False)
    monkeypatch.setattr(app_state, 'tableview', FakeTable(), raising=False)
    from windows.review_dialog import ReviewDialog
    d = ReviewDialog()
    d.cb_engine.addItem('RevisoreFinto')
    d.cb_engine.setCurrentText('RevisoreFinto')
    monkeypatch.setitem(engines.ENGINES, 'revisorefinto', ia)
    return d, ia


def test_finestra_propone_ma_non_cambia_nulla_finche_non_si_applica(qapp, monkeypatch):
    righe = [riga('One', 'Uno'), riga('Two', 'Due', FLAG_PROGRESS), riga('Three', 'Tre', FLAG_VALIDATED)]
    d, ia = prepara(monkeypatch, righe)
    d.cb_scope.setCurrentIndex(1)                       # non validate
    d.start_click()
    d._ReviewDialog__pool.waitForDone()
    qapp.processEvents()

    assert d.table.rowCount() == 2                      # la validata è esclusa da questa scelta
    assert [r.translate for r in righe] == ['Uno', 'Due', 'Tre']      # nulla cambiato
    assert d.checked_rows() == [] and not d.btn_apply.isEnabled()      # niente accettato in automatico

    d.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    assert d.btn_apply.isEnabled()
    assert d.apply() == 1
    assert [r.translate for r in righe] == ['Uno (rivista)', 'Due', 'Tre']
    assert righe[0].flag == FLAG_TRANSLATED
    assert d.table.rowCount() == 1                      # la riga applicata esce dall'elenco


def test_finestra_non_tocca_righe_cambiate_nel_frattempo_e_tiene_la_convalida(qapp, monkeypatch):
    righe = [riga('One', 'Uno'), riga('Three', 'Tre', FLAG_VALIDATED)]
    d, ia = prepara(monkeypatch, righe)
    d.cb_scope.setCurrentIndex(2)                       # tutte, anche validate
    d.start_click()
    d._ReviewDialog__pool.waitForDone()
    qapp.processEvents()
    assert d.table.rowCount() == 2
    d.set_all(True)
    righe[0].translate = 'Uno modificato a mano'        # l'utente cambia la riga mentre la finestra è aperta
    assert d.apply() == 1
    assert righe[0].translate == 'Uno modificato a mano'
    assert righe[1].translate == 'Tre (rivista)' and righe[1].flag == FLAG_VALIDATED


def test_finestra_senza_righe_o_motore_non_pronto_non_parte(qapp, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    messaggi = []
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: messaggi.append('info'))
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: messaggi.append('warn'))
    d, ia = prepara(monkeypatch, [riga('One', 'Uno')])
    d.cb_scope.setCurrentIndex(0)                       # righe con problemi: nessuna
    d.start_click()
    assert messaggi == ['info'] and ia.chiamate == []
    ia.available = False
    d.start_click()
    assert messaggi == ['info', 'warn']


def test_proposta_con_forma_a_barra_viene_corretta_con_i_tag():
    e = Revisore(lambda i: risposta({'1': {'translation': 'Sei stanco/a', 'reason': 'genere'}}))
    r = review.review_pairs(e, [('You are tired', 'Sei stanco')])
    assert [p.proposed for p in r.proposals] == ['Sei stanc{M0.o}{F0.a}']


def test_prompt_ha_esempi_e_divieto_della_barra():
    p = review.review_prompt()
    assert 'REVIEW EXAMPLES' in p and 'Never write gender with a slash' in p


# --- righe scambiate dai modelli piccoli (segnalazione 2 su GitHub)

FARMACI = [('Antibiotics', 'Antibiotika'), ('Antihypertensive', 'Blutdruck Katze'), ('Aspirin', 'Aspirin'),
           ('Apixaban', 'Apixaban Hund'), ('Insulin', 'Insulin')]
GIUSTE = dict(FARMACI, Antihypertensive='Blutdrucksenker', Apixaban='Apixaban')


class Scambia(Revisore):
    """Con più righe insieme sposta le risposte di un posto; da sole le dà giuste."""
    def __init__(self, ricopia_originale):
        super().__init__(None)
        self.ricopia = False
        self.ricopia_originale = ricopia_originale

    def complete(self, system_prompt, user_message):
        inviati = json.loads(user_message)
        self.chiamate.append(inviati)
        chiavi, originali = list(inviati), [v['source'] for v in inviati.values()]
        spostati = originali[1:] + originali[:1]
        return risposta({k: {'translation': GIUSTE[s], 'reason': 'x', **({'source': s} if self.ricopia_originale else {})}
                         for k, s in zip(chiavi, spostati)})


@pytest.mark.parametrize('ricopia', [True, False])
def test_risposte_spostate_non_finiscono_sulla_riga_sbagliata(ricopia):
    e = Scambia(ricopia)
    r = review.review_pairs(e, FARMACI)
    assert {p.source: p.proposed for p in r.proposals} == {'Antihypertensive': 'Blutdrucksenker', 'Apixaban': 'Apixaban'}
    assert r.unchanged == 3 and r.failed == {} and [len(c) for c in e.chiamate] == [5, 1, 1, 1, 1, 1]


def test_risposta_uguale_alla_traduzione_di_un_altra_riga_si_richiede_da_sola():
    def f(inviati):
        if len(inviati) > 1:
            return risposta({k: {'translation': 'Aspirina' if v['source'] == 'Apixaban' else v['translation']} for k, v in inviati.items()})
        return risposta({'1': {'translation': 'Apixaban', 'reason': 'x'}})
    r = review.review_pairs(Revisore(f), [('Aspirin', 'Aspirina'), ('Apixaban', 'Gatto')])
    assert [(p.source, p.proposed) for p in r.proposals] == [('Apixaban', 'Apixaban')]


def test_riga_sola_che_parla_d_altro_si_scarta():
    e = Revisore(lambda i: risposta({'1': {'source': 'Aspirin', 'translation': 'Aspirina'}}))
    r = review.review_pairs(e, [('Apixaban', 'Gatto')])
    assert r.proposals == [] and len(r.failed) == 1


def test_gruppi_piccoli_sul_proprio_pc():
    e = Revisore(lambda i: risposta({k: {'translation': v['translation']} for k, v in i.items()}))
    e.slow = True
    assert review.review_pairs(e, [(f's{i}', f't{i}') for i in range(10)]).unchanged == 10
    assert max(len(c) for c in e.chiamate) == review.SLOW_PAIRS <= 5
