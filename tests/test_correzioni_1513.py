# -*- coding: utf-8 -*-

"""Difetti segnalati provando il programma su HomeRegions.package (versione 1.5.13)."""

from types import SimpleNamespace

import pytest

from finestra_traduzione_aiuto import traduci_dal_tasto_destro

from engines.base import Response
from engines.casing import match_case
from engines.placeholders import check_placeholders, repair_entities, repair_placeholders
from packer.resource import ResourceID
from singletons.config import config
from singletons.rule_issues import RuleIssues
from storages.records import MainRecord
from utils.constants import FLAG_PROGRESS, FLAG_UNVALIDATED, FLAG_VALIDATED

SORGENTE = ('Welcome to Home Regions, created by Kuttoe &amp; LeRoiDeTout, based on the original mod by SHUSHU.'
            '\\n\\nGame Version: {1.String}\\nMod Version: {2.String}')
# quello che il modello restituisce: &amp; decodificato e maiuscole perse nelle ultime due righe
DAL_MODELLO = ('Benvenuti in Home Regions, creato da Kuttoe & LeRoiDeTout, basato sul mod originale di SHUSHU.'
               '\\n\\nVersione del gioco: {1.String}\\nVersione del mod: {2.String}')


@pytest.fixture(autouse=True)
def italiano():
    config.set_value('translation', 'keep_case', True)
    config.set_value('translation', 'destination', 'ITA_IT')


# --- &amp; ripristinato ---------------------------------------------------------------------------------------------

def test_ampersand_decodificato_si_rimette():
    out = repair_entities(SORGENTE, DAL_MODELLO)
    assert 'Kuttoe &amp; LeRoiDeTout' in out
    assert check_placeholders(SORGENTE, out) == []


def test_entita_lt_gt_e_tag_veri_non_si_toccano():
    assert repair_entities('&lt;{0.String}&gt; : {2.String}', '<{0.String}> : {2.String}') == '&lt;{0.String}&gt; : {2.String}'
    assert repair_entities('Use <b>bold</b> &amp; more', 'Usa <b>grassetto</b> & altro') == 'Usa <b>grassetto</b> &amp; altro'


def test_se_l_entita_c_e_gia_non_si_cambia_nulla():
    assert repair_entities('A &amp; B', 'A &amp; B') == 'A &amp; B'
    assert repair_entities('A and B', 'A & B') == 'A & B'          # l'originale non aveva l'entità: niente


def test_repair_placeholders_include_le_entita():
    assert '&amp;' in repair_placeholders('Tom &amp; Jo', 'Tom & Jo')


# --- maiuscole su più righe -----------------------------------------------------------------------------------------

def test_maiuscole_riga_per_riga():
    out = match_case(SORGENTE, repair_entities(SORGENTE, DAL_MODELLO))
    assert 'Versione del Gioco: {1.String}' in out and 'Versione del Mod: {2.String}' in out
    assert out.startswith('Benvenuti in Home Regions')                # la prima riga non è un titolo: resta com'è


def test_maiuscole_righe_diverse_in_numero_si_comporta_come_prima():
    assert match_case('Game Version\\nMod Version', 'versione del gioco') == 'Versione del Gioco'   # tutto il testo come un titolo (come prima)


def test_riga_singola_invariata():
    assert match_case('Mod Settings Menu', 'menu delle impostazioni del mod') == 'Menu delle Impostazioni del Mod'


# --- il percorso "Tradurre" con un motore IA applica le stesse correzioni -----------------------------------------------

def test_motore_ia_percorso_riga_singola_corregge_maiuscole_ed_entita(monkeypatch):
    import engines

    class IaFinta:
        name = 'IaFinta'
        protects_placeholders = False

        @staticmethod
        def translate(text):
            return Response(200, DAL_MODELLO, ())

    monkeypatch.setattr(engines, 'get_engine', lambda nome: IaFinta())
    r = engines.translate('IaFinta', SORGENTE)
    assert r.status_code == 200 and not r.warnings
    assert 'Kuttoe &amp; LeRoiDeTout' in r.text and 'Versione del Gioco' in r.text


# --- celle arancioni: la convalida manuale vale come "visto" ----------------------------------------------------------

def riga(source, translate, flag=FLAG_VALIDATED, n=1):
    rid = ResourceID(group=0x80000000, type=0x220557DA, instance=0x00AABBCCDDEEFF11)
    return MainRecord(n, n, rid.instance, rid.group, source, translate, flag, rid, rid, 'pkg', None, None, (n,) * 4, '')


def test_convalida_a_mano_toglie_il_colore_finche_il_testo_non_cambia():
    ri = RuleIssues()
    r = riga('Hello {0.Name}', 'Ciao')                      # manca il segnaposto: errore
    assert ri.check_item(r) and ri.worst(r) is not None
    ri.accept([r])
    assert ri.worst(r) is None and ri.check_item(r) == []    # anche ricontrollando (Controlla traduzioni)
    r.translate = 'Salve'                                     # il testo cambia: si ricontrolla
    assert ri.check_item(r) and ri.worst(r) is not None


def test_senza_convalida_manuale_resta_segnalata():
    ri = RuleIssues()
    r = riga('Hello {0.Name}', 'Ciao')
    ri.check_item(r)
    assert ri.worst(r) is not None


def test_il_comando_menu_convalida_e_accetta(monkeypatch):
    import windows.main_window as mw
    ri = RuleIssues()
    monkeypatch.setattr(mw, 'rule_issues', ri)
    monkeypatch.setattr(mw, 'undo', SimpleNamespace(wrap=lambda i: None, commit=lambda: None))
    monkeypatch.setattr(mw.app_state, 'packages_storage', SimpleNamespace(enabled=True), raising=False)
    r = riga('Hello {0.Name}', 'Ciao', FLAG_PROGRESS)
    ri.check_item(r)
    falso = SimpleNamespace(tableview=SimpleNamespace(selected_items=lambda: [r], refresh=lambda: None),
                            colorbar=SimpleNamespace(resfesh=lambda: None))
    mw.MainWindow.validate_selected(falso, FLAG_VALIDATED)
    assert r.flag == FLAG_VALIDATED and ri.worst(r) is None
    r2 = riga('Hello {0.Name}', 'Ciao', FLAG_UNVALIDATED, 2)
    mw.MainWindow.validate_selected(SimpleNamespace(tableview=SimpleNamespace(selected_items=lambda: [r2], refresh=lambda: None),
                                                    colorbar=SimpleNamespace(resfesh=lambda: None)), FLAG_PROGRESS)
    assert r2.flag == FLAG_PROGRESS


# --- tasto destro > Traduci: il resoconto è nel registro della finestra, non in un avviso alla fine -------------------

def test_righe_da_rivedere_scritte_nel_registro_non_come_errore(monkeypatch):
    righe, testo, html = traduci_dal_tasto_destro(
        monkeypatch, ['A', 'B'], {'A': Response(200, 'a', ()), 'B': Response(200, 'b', ('manca {0.X}',))})
    assert righe[1].flag == FLAG_PROGRESS and 'Da rivedere "B": manca {0.X}' in testo
    assert 'Finito: 1 tradotte, 1 da rivedere, 0 non tradotte.' in testo and html.count('color:#') <= 1


def test_errore_vero_scritto_in_rosso_e_si_ferma(monkeypatch):
    righe, testo, html = traduci_dal_tasto_destro(
        monkeypatch, ['A', 'B', 'C'], {'A': Response(200, 'a', ()), 'B': Response(500, 'servizio giù', ()), 'C': Response(200, 'c', ())})
    assert 'servizio giù' in testo and '1 tradotte, 0 da rivedere, 1 non tradotte' in testo
    assert righe[0].translate == 'a' and righe[2].translate == 'C'          # quelle dopo l'errore non partono
