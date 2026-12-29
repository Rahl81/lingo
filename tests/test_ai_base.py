# -*- coding: utf-8 -*-

import json
from types import SimpleNamespace

import pytest

import engines
from engines import http
from engines.ai_base import AiEngine, Completion, parse_json_object, make_groups, DEFAULT_SYSTEM_PROMPT


class Finto(AiEngine):
    """Servizio IA finto. `risposte` è una lista di funzioni (ids_inviati -> Completion) usate in ordine;
    finite quelle, risponde sempre bene (traduce 'Hello' in 'Ciao' e mette il prefisso 'IT:')."""
    name = 'FintoIA'

    def __init__(self, risposte=None):
        self.risposte = list(risposte or [])
        self.chiamate = []       # dizionari {id: testo} ricevuti
        self.sistemi = []

    def complete(self, system_prompt, user_message):
        inviati = json.loads(user_message)
        self.chiamate.append(inviati)
        self.sistemi.append(system_prompt)
        if self.risposte:
            return self.risposte.pop(0)(inviati)
        return bene(inviati)


def bene(inviati, **kw):
    return Completion(200, json.dumps({k: 'IT:' + v.replace('Hello', 'Ciao') for k, v in inviati.items()},
                                      ensure_ascii=False), kw.get('i', 10), kw.get('o', 20), 'stop')


def senza(*ids_da_togliere):
    def f(inviati):
        ok = {k: 'IT:' + v for k, v in inviati.items() if k not in ids_da_togliere}
        return Completion(200, json.dumps(ok), 10, 20, 'stop')
    return f


@pytest.fixture(autouse=True)
def niente_cancel():
    http.cancel_event.clear()
    yield
    http.cancel_event.clear()


# ---------- lettura della risposta

def test_parse_json_pulito_e_con_recinto():
    assert parse_json_object('{"1": "a"}') == {'1': 'a'}
    assert parse_json_object('```json\n{"1": "a"}\n```') == {'1': 'a'}
    assert parse_json_object('Ecco:\n{"1": "a"}\nFatto.') == {'1': 'a'}
    assert parse_json_object('<think>ragiono {su} cose</think>{"1": "a"}') == {'1': 'a'}


def test_parse_json_non_valido():
    for t in ('', 'niente json', '{"1": "tronca', '[1, 2]', None):
        assert parse_json_object(t) is None


def test_gruppi_per_numero_e_per_caratteri():
    assert [len(g) for g in make_groups([f't{i}' for i in range(200)], max_items=80)] == [80, 80, 40]
    assert [len(g) for g in make_groups(['aaaa'] * 5, max_items=80, max_chars=9)] == [2, 2, 1]
    assert make_groups(['x' * 50], max_chars=10) == [['x' * 50]]  # una stringa lunga sta da sola


# ---------- caso normale

def test_traduzione_normale_con_duplicati_e_testi_vuoti():
    m = Finto()
    r = m.translate_texts(['Hello', 'World', 'Hello', '', '  '])
    assert r.translations == {'Hello': 'IT:Ciao', 'World': 'IT:World', '': '', '  ': '  '}
    assert r.failed == {} and r.error is None
    assert len(m.chiamate) == 1
    assert m.chiamate[0] == {'1': 'Hello', '2': 'World'}  # duplicati e vuoti non vengono inviati
    assert (r.calls, r.input_tokens, r.output_tokens) == (1, 10, 20)


def test_prompt_di_sistema_predefinito_e_personalizzato():
    m = Finto()
    m.translate_texts(['Hello'])
    m.translate_texts(['Hello'], system_prompt='PROMPT MIO')
    from engines.prompt import build_system_prompt
    assert m.sistemi == [build_system_prompt(), 'PROMPT MIO']   # senza prompt indicato: regole e glossario del progetto
    assert 'JSON object' in DEFAULT_SYSTEM_PROMPT and 'JSON object' in m.sistemi[0]


def test_progresso():
    m = Finto()
    visti = []
    m.translate_texts([f't{i}' for i in range(5)], max_items=2, on_progress=lambda a, b: visti.append((a, b)))
    assert visti == [(2, 5), (4, 5), (5, 5)]


# ---------- errori della risposta: si rifanno solo le stringhe fallite

def test_id_mancante_rifatto_da_solo():
    m = Finto([senza('2')])
    r = m.translate_texts(['a', 'b', 'c'])
    assert r.failed == {} and r.translations == {'a': 'IT:a', 'b': 'IT:b', 'c': 'IT:c'}
    assert len(m.chiamate) == 2
    assert m.chiamate[1] == {'1': 'b'}  # il secondo invio contiene solo la stringa mancante


def test_id_in_piu_ignorati():
    def con_extra(inviati):
        d = {k: 'IT:' + v for k, v in inviati.items()}
        d['99'] = 'intruso'
        return Completion(200, json.dumps(d))
    r = Finto([con_extra]).translate_texts(['a'])
    assert r.translations == {'a': 'IT:a'} and r.failed == {}


def test_valori_non_validi_e_numeri():
    def strano(inviati):
        return Completion(200, json.dumps({'1': ['lista'], '2': 7, '3': True, '4': '   '}))
    m = Finto([strano])
    r = m.translate_texts(['a', 'b', 'c', 'd', '7'])
    assert r.translations['b'] == '7'                     # un numero diventa testo
    assert r.translations['7'] == '7' and '5' not in m.chiamate[0]     # senza parole non si chiede al motore
    assert m.chiamate[1] == {'1': 'a', '2': 'c', '3': 'd'}  # gli altri 3 sono rifatti
    assert r.failed == {}


def test_stringa_che_non_riesce_mai_finisce_tra_le_fallite():
    vuota = lambda inv: Completion(200, json.dumps({k: '' for k in inv}))
    m = Finto([vuota, vuota, vuota])
    r = m.translate_texts(['a'])
    assert r.failed == {'a': 'traduzione vuota'} and r.translations == {}
    assert len(m.chiamate) == 3  # primo invio + 2 nuovi tentativi, non di più


def test_risposta_troncata_gruppi_piu_piccoli():
    rotta = lambda inv: Completion(200, '{"1": "IT:a", "2": "IT:b", "3": "tronc', 10, 20, 'length')
    m = Finto([rotta])
    r = m.translate_texts(['a', 'b', 'c', 'd'], max_items=4)
    assert [len(c) for c in m.chiamate] == [4, 2, 2]
    assert r.failed == {} and len(r.translations) == 4


def test_solo_le_fallite_tra_piu_gruppi():
    m = Finto([bene, senza('1')])  # gruppo 1 ok; gruppo 2 perde la prima stringa
    r = m.translate_texts(['a', 'b', 'c', 'd'], max_items=2)
    assert r.failed == {} and len(r.translations) == 4
    assert len(m.chiamate) == 3 and m.chiamate[2] == {'1': 'c'}


# ---------- segnaposto

def test_segnaposto_alterati_si_rifa_e_poi_va_bene():
    perso = lambda inv: Completion(200, json.dumps({k: 'Ciao' for k in inv}))
    m = Finto([perso])
    r = m.translate_texts(['Hello {0.SimFirstName}'])
    assert r.translations == {'Hello {0.SimFirstName}': 'IT:Ciao {0.SimFirstName}'}
    assert r.warnings == {} and len(m.chiamate) == 2


def test_segnaposto_sempre_alterati_accettata_da_rivedere():
    perso = lambda inv: Completion(200, json.dumps({k: 'Ciao' for k in inv}))
    m = Finto([perso, perso, perso])
    r = m.translate_texts(['Hello {0.SimFirstName}'])
    # il modello insiste: gli si manda solo la parola, il codice lo rimette il programma
    assert r.translations == {'Hello {0.SimFirstName}': 'IT:Ciao {0.SimFirstName}'} and m.chiamate[3] == {'1': 'Hello'}
    assert r.warnings == {} and r.failed == {} and len(m.chiamate) == 4


def test_segnaposto_alterati_poi_id_mancante_tiene_la_prima_versione():
    perso = lambda inv: Completion(200, json.dumps({k: 'Ciao' for k in inv}))
    nulla = lambda inv: Completion(200, '{}')
    r = Finto([perso, nulla, nulla]).translate_texts(['Hello {0.SimFirstName}'])
    assert r.translations == {'Hello {0.SimFirstName}': 'Ciao'}
    assert r.warnings and r.failed == {}


def test_i_segnaposto_arrivano_al_modello_senza_sostituzioni():
    m = Finto()
    m.translate_texts(['Hi {0.SimFirstName}, <b>you</b>\\nbye'])
    assert m.chiamate[0] == {'1': 'Hi {0.SimFirstName}, <b>you</b>\\nbye'}


# ---------- errori del servizio e stop

def test_errore_chiave_non_valida_ferma_tutto():
    m = Finto([lambda inv: Completion(401, 'Chiave API non valida.')])
    r = m.translate_texts(['a', 'b', 'c'], max_items=1)
    assert r.error == 'Chiave API non valida.' and r.status_code == 401
    assert len(m.chiamate) == 1                                   # non insiste
    assert set(r.failed) == {'a', 'b', 'c'} and r.translations == {}


def test_errore_dopo_un_gruppo_riuscito_conserva_il_lavoro_fatto():
    m = Finto([bene, lambda inv: Completion(500, 'Servizio non disponibile')])
    r = m.translate_texts(['a', 'b'], max_items=1)
    assert r.translations == {'a': 'IT:a'} and r.failed == {'b': 'Servizio non disponibile'}
    assert r.error == 'Servizio non disponibile'


def test_stop_richiesto_dal_chiamante_tetto_di_spesa():
    stato = {'n': 0}

    def stop():
        stato['n'] += 1
        return 'Tetto di spesa raggiunto.' if stato['n'] > 1 else None

    m = Finto()
    r = m.translate_texts(['a', 'b', 'c'], max_items=1, should_stop=stop)
    assert len(m.chiamate) == 1
    assert r.stopped == 'Tetto di spesa raggiunto.'
    assert r.translations == {'a': 'IT:a'} and set(r.failed) == {'b', 'c'}


def test_stop_utente_con_cancel_event():
    http.cancel_event.set()
    m = Finto()
    r = m.translate_texts(['a'])
    assert m.chiamate == [] and r.stopped == 'Traduzione interrotta.' and 'a' in r.failed


def test_annullato_durante_la_chiamata():
    m = Finto([lambda inv: Completion(http.CODICE_ANNULLATO, 'Traduzione interrotta.')])
    r = m.translate_texts(['a', 'b'])
    assert r.stopped == 'Traduzione interrotta.' and r.error is None and set(r.failed) == {'a', 'b'}


# ---------- interfaccia comune (una stringa) e collegamento a engines.translate

def test_translate_singola_ok_e_errori():
    assert Finto().translate('Hello').text == 'IT:Ciao'
    r = Finto([lambda inv: Completion(403, 'No')]).translate('Hello')
    assert (r.status_code, r.text) == (403, 'No')
    vuota = lambda inv: Completion(200, json.dumps({k: '' for k in inv}))
    r = Finto([vuota, vuota, vuota]).translate('Hello')
    assert r.status_code == 422 and 'traduzione vuota' in r.text


def test_engines_translate_con_motore_ia_non_sostituisce_segnaposto(monkeypatch):
    m = Finto()
    monkeypatch.setitem(engines.ENGINES, 'fintoia', m)
    r = engines.translate('FintoIA', 'Hello {0.SimFirstName}\\nbye')
    assert m.chiamate[0] == {'1': 'Hello {0.SimFirstName}\\nbye'}   # nessun (0) e \n letterale intatto
    assert r.text == 'IT:Ciao {0.SimFirstName}\\nbye' and r.warnings == ()


def test_engines_translate_motore_ia_segnala_segnaposto_persi(monkeypatch):
    perso = lambda inv: Completion(200, json.dumps({k: 'Ciao' for k in inv}))
    monkeypatch.setitem(engines.ENGINES, 'fintoia', Finto([perso, perso, perso]))
    r = engines.translate('FintoIA', 'Hello {0.SimFirstName}')
    assert r.status_code == 200 and r.warnings == () and r.text == 'IT:Ciao {0.SimFirstName}'
    vuota = lambda inv: Completion(500, 'giù')                 # se nemmeno a pezzi si riesce, si dice che cosa manca
    monkeypatch.setitem(engines.ENGINES, 'fintoia', Finto([perso, perso, perso, vuota]))
    assert engines.translate('FintoIA', 'Hello {0.SimFirstName}').warnings == ('manca {0.SimFirstName}',)


# ---------- POST con nuovi tentativi

def test_post_json_riprova_su_429(monkeypatch):
    risposte = [SimpleNamespace(status_code=429, headers={'Retry-After': '3'}, content=b''),
                SimpleNamespace(status_code=200, headers={}, content=b'{}')]
    corpi, pause = [], []

    def finto_post(url, json=None, headers=None, timeout=None):
        corpi.append((url, json, timeout))
        return risposte.pop(0)

    monkeypatch.setattr(http, 'make_session', lambda: SimpleNamespace(post=finto_post))
    monkeypatch.setattr(http, 'pause', lambda s: pause.append(s) or True)
    req, errore = http.post_json_with_retry('http://x/y', {'a': 1}, {}, http.Throttle(0), 'IA')
    assert errore is None and req.status_code == 200
    assert corpi == [('http://x/y', {'a': 1}, 120)] * 2
    assert 3.0 in pause  # Retry-After rispettato


def test_segnaposto_modificato_dal_modello_viene_ripristinato_e_segnalato():
    class Sbaglia(AiEngine):
        name = 'Sbaglia'
        chiamate = 0

        def complete(self, s, u):
            self.chiamate += 1
            return Completion(200, json.dumps({'1': '{0.Impostazioni} Stringhe'}), 1, 1, 'stop')

    m = Sbaglia()
    r = m.translate_texts(['{0.String} Settings'])
    assert r.translations == {'{0.String} Settings': '{0.String} Impostazioni Stringhe'}
    assert 'ripristinato' in r.warnings['{0.String} Settings'][0] and m.chiamate == 1   # nessun nuovo tentativo


@pytest.mark.nostre_regole
def test_correzioni_di_genere_applicate_alle_traduzioni_dei_motori():
    class ConTag(AiEngine):
        name = 'ConTag'

        def complete(self, s, u):
            return Completion(200, json.dumps({'1': "Sei {M0.è}{F0.è} {M0.un}{F0.una} Amant{M0.e}{F0.e}", '2': "un{M0.'}{F0.'} Sim"}), 1, 1, 'stop')

    r = ConTag().translate_texts(['You are a Lover', 'A Sim'])
    assert r.translations['You are a Lover'] == 'Sei è {M0.un}{F0.una} Amante'
    assert r.translations['A Sim'] == '{M0.un}{F0.una} Sim'
