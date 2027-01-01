# -*- coding: utf-8 -*-
"""codici, & e glossario rispettati da tutti i motori, regole aggiunte dal tasto destro, stanza di Lingo."""

import os

import pytest

import engines
from engines import casing, glossary, memory, obey, prompt, rules, user_rules
from engines.base import Response, TranslationEngine
from singletons.config import config


@pytest.fixture(autouse=True)
def file_miei(tmp_path, monkeypatch):
    config.set_value('translation', 'destination', 'ITA_IT')
    config.set_value('glossary', 'file', str(tmp_path / 'g.yaml'))
    monkeypatch.setattr(user_rules, 'USER_FILE', str(tmp_path / 'regole_aggiunte.yaml'))
    monkeypatch.setattr(prompt, 'RULES_FILE', str(tmp_path / 'regole_it.yaml'))
    monkeypatch.setattr(prompt, 'USER_RULES_FILE', str(tmp_path / 'regole.yaml'))
    return tmp_path


@pytest.fixture(scope='module')
def qapp():
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def voce(en, it, how=glossary.SEGUE):
    glossary.save_user(glossary.load_user() + [glossary.Entry(en, it, how)])


class Archivio(TranslationEngine):
    """Come MyMemory: per certe frasi risponde con una 'simile' del suo archivio, senza codici."""
    name = 'Archivio'

    def __init__(self, risposte):
        self.risposte, self.chiesti = risposte, []

    def translate(self, text):
        self.chiesti.append(text)
        return Response(200, self.risposte.get(text, text))


def motore(monkeypatch, risposte):
    m = Archivio(risposte)
    monkeypatch.setitem(engines.ENGINES, 'archivio', m)
    return m


# --- righe viste nell'uso vero

@pytest.mark.parametrize('testo', ['{0.String} (§ 200)', '{0.String} (§ 50)', '{0.String} (§ 25)', '§ 25', '{0.Number}%'])
def test_solo_codici_e_numeri_restano_identici(monkeypatch, testo):
    m = motore(monkeypatch, {})
    assert engines.translate('archivio', testo) == Response(200, testo) and m.chiesti == []


def test_codice_perso_si_rimette(monkeypatch):
    m = motore(monkeypatch, {'(0) (Debug)': 'DEBUG', 'Debug': 'Debug'})
    assert engines.translate('archivio', '{1.String} (Debug)') == Response(200, '{1.String} (Debug)')
    assert m.chiesti == ['(0) (Debug)', 'Debug']


def test_numero_sparito_si_ritraduce(monkeypatch):
    motore(monkeypatch, {'Level 25 (0)': 'Livello (0)', 'Level': 'Livello'})
    assert engines.translate('archivio', 'Level 25 {0.String}').text == 'Livello 25 {0.String}'


@pytest.mark.parametrize('originale, tradotto, giusto', [
    ('Dental & Gum Care', 'IGIENE DENTALE E GOMMA', 'Igiene Dentale & Gomma'),
    ('Pregnancy & Childbirth', 'GRAVIDANZA E NASCITA', 'Gravidanza & Nascita'),
    ('PERSONAL CARE & WELLNESS', 'CURA PERSONALE E BENESSERE', 'CURA PERSONALE & BENESSERE'),
    ('Nicotine Replacement', 'SOSTITUTI DEL TABACCO', 'Sostituti del Tabacco'),
    ('Bed &amp; Bath', 'Letto e bagno', 'Letto &amp; Bagno'),
    ('Salt and Pepper & Oil', 'Sale e Pepe e Olio', 'Sale e Pepe & Olio'),
    ('You and me', 'Tu ed io', 'Tu ed io'),
    ('Q&A', 'Domande e risposte', 'Domande e risposte'),
])
def test_e_commerciale_e_maiuscole(originale, tradotto, giusto):
    assert casing.match_case(originale, rules.fix_text(originale, tradotto)) == giusto


@pytest.mark.parametrize('lingua, tradotto, giusto', [
    ('GER_DE', 'Bett und Bad', 'Bett & Bad'), ('FRE_FR', 'Lit et bain', 'Lit & bain'), ('SPA_EA', 'Cama y baño', 'Cama & baño'),
    ('RUS_RU', 'Кровать и ванна', 'Кровать & ванна'), ('CHS_CN', '床和浴室', '床 & 浴室'), ('JPN_JP', 'ベッドとバス', 'ベッド & バス'),
    ('POL_PL', 'Łóżko i wanna', 'Łóżko & wanna'), ('DAN_DK', 'Seng og bad', 'Seng & bad')])
def test_e_commerciale_in_ogni_lingua(lingua, tradotto, giusto):
    assert obey.keep_symbols('Bed & Bath', tradotto, lingua) == giusto
    config.set_value('translation', 'destination', lingua)
    assert '"&"' in prompt.build_system_prompt()


def test_e_commerciale_nel_glossario_non_segnala_piu():
    voce('&', '&')
    assert [i.code for i in rules.check_text('Dental & Gum Care', 'Igiene Dentale & Gengive')] == []
    assert 'segnaposto' in [i.code for i in rules.check_text('Dental & Gum Care', 'Igiene Dentale, Gengive')]


def test_sigle_e_maiuscole_volute_restano():
    assert casing.unshout('The UI Menu', 'IL MENU UI') == 'il menu UI'
    assert casing.unshout('WARNING: save now', 'ATTENZIONE: salva ora') == 'ATTENZIONE: salva ora'
    assert casing.unshout('BUY', 'COMPRA') == 'COMPRA'


# --- glossario: comanda sempre

def test_glossario_testo_intero_senza_motore(monkeypatch):
    voce('Household', 'Famiglia')
    m = motore(monkeypatch, {'Household': 'Nucleo'})
    assert engines.translate('archivio', 'Household').text == 'Famiglia'
    assert engines.translate('archivio', 'household').text == 'famiglia' and m.chiesti == []


def test_glossario_dentro_la_frase_con_un_traduttore_automatico(monkeypatch):
    voce('household', 'famiglia')
    motore(monkeypatch, {'Your household is big': 'La tua casa è grande', 'Your famiglia is big': 'La tua famiglia è grande'})
    assert engines.translate('archivio', 'Your household is big') == Response(200, 'La tua famiglia è grande')


def test_glossario_con_un_modello_che_non_ascolta(monkeypatch):
    import json
    from engines.ai_base import AiEngine, Completion

    class Testardo(AiEngine):
        name, min_interval, visti = 'Testardo', 0, []

        def complete(self, system, user):
            testi = json.loads(user)
            self.visti.append(testi)
            return Completion(200, json.dumps({k: v.replace('Your', 'La tua').replace('household', 'casa') for k, v in testi.items()}))

    voce('household', 'famiglia')
    r = Testardo().translate_texts(['Your household'], 'prompt')
    assert r.translations == {'Your household': 'La tua famiglia'} and r.warnings == {}
    assert Testardo.visti == [{'1': 'Your household'}, {'1': 'Your famiglia'}]


def test_voce_piu_lunga_vince_e_numero_del_sim_non_conta():
    voce('baby', 'bebè')
    voce('baby shower', 'festa del bebè')
    voce('Overwhelmed', 'Sopraffatt{M0.o}{F0.a}')
    assert [e.en for e in obey.missing_terms('A baby shower', 'Una doccia')] == ['baby shower']
    assert obey.missing_terms('{1.SimName} is overwhelmed', '{1.SimName} è sopraffatt{M1.o}{F1.a}') == []


def test_dizionario_vecchio_non_scavalca_il_glossario():
    cerca = {'Your household': ['La tua casa'], 'Bed & Bath': ['Letto e Bagno']}
    trovate = lambda: memory.lookup(list(cerca), search=cerca.get, ready=lambda: True)
    assert trovate().hits == {'Your household': 'La tua casa', 'Bed & Bath': 'Letto & Bagno'}
    voce('household', 'famiglia')
    assert trovate().to_translate == ['Your household']


# --- regole aggiunte

def test_regola_aggiunta_vale_subito_e_solo_nella_sua_lingua(monkeypatch):
    m = motore(monkeypatch, {})
    user_rules.add([user_rules.UserRule('Go Here', 'Vai Qui', '', 'ITA'), user_rules.UserRule(instruction='Usa il tu.', language='ITA')])
    assert engines.translate('archivio', 'Go Here').text == 'Vai Qui' and m.chiesti == []
    testo = prompt.build_system_prompt()
    assert '"Go Here" -> "Vai Qui"' in testo and '- Usa il tu.' in testo
    assert testo.index('RULES DECIDED BY THE USER') > testo.index('CAPITALIZATION')
    assert rules.check_text('Go Here', 'Vai Qui') == []
    assert memory.lookup(['Go Here'], search=lambda t: ['Vai qua'], ready=lambda: True).hits == {'Go Here': 'Vai Qui'}
    config.set_value('translation', 'destination', 'GER_DE')
    assert engines.translate('archivio', 'Go Here').text == 'Go Here' and 'Vai Qui' not in prompt.build_system_prompt()


def test_regole_aggiunte_file_rovinato_non_si_riscrive(file_miei):
    f = file_miei / 'regole_aggiunte.yaml'
    f.write_text('regole:\n  - en: "a\n', encoding='utf-8')
    assert any('regole_aggiunte.yaml' in p for p in prompt.problems('ITA_IT'))
    with pytest.raises(ValueError):
        user_rules.add([user_rules.UserRule('a', 'b', '', 'ITA')])
    assert f.read_text(encoding='utf-8') == 'regole:\n  - en: "a\n'


def test_i_file_dell_utente_non_escono_e_non_si_perdono():
    from engines import updater
    from tools import export_public, make_release
    assert export_public.is_private('regole_aggiunte.yaml') and export_public.is_private('stanze/mia.png')
    assert not make_release.included('regole_aggiunte.yaml') and not make_release.included(os.path.join('stanze', 'mia.png'))
    assert 'regole_aggiunte.yaml' in updater.USER_FILES and 'stanze' in updater.USER_DIRS
    script = open('build.ps1', encoding='utf-8').read()
    assert "'regole_aggiunte.yaml'" in script and "'stanze'" in script


class Riga:
    def __init__(self, source, translate):
        self.source, self.translate = source, translate


def test_finestra_aggiungi(qapp):
    from PySide6.QtCore import Qt
    from windows.teach_dialog import AddedRulesDialog, EXACT, GLOSSARY, RULES, TeachDialog
    d = TeachDialog([Riga('Household', 'Famiglia'), Riga('Lot', 'Lotto'), Riga('Lot', 'Lotto')], GLOSSARY)
    assert d.table.rowCount() == 2
    d.table.item(1, EXACT).setCheckState(Qt.CheckState.Checked)
    d.save()
    assert [(e.en, e.it, e.maiuscole) for e in glossary.load_user()] == [('Household', 'Famiglia', 'segue'), ('Lot', 'Lotto', 'esatte')]

    d = TeachDialog([Riga('Hi {0.SimFirstName}', 'Ciao'), Riga('Same', 'Same')], RULES)
    d.save()
    assert '{0.SimFirstName}' in d.lbl_problem.text() and user_rules.load() == []      # una regola rotta non si salva
    d.table.item(0, 1).setText('Ciao {0.SimFirstName}')
    d.table.item(1, 1).setText('Uguale')
    d.edt_instruction.setPlainText('Usa il tu.')
    d.save()
    assert [(r.en, r.text, r.instruction) for r in user_rules.load()] == [
        ('Hi {0.SimFirstName}', 'Ciao {0.SimFirstName}', ''), ('Same', 'Uguale', ''), ('', '', 'Usa il tu.')]

    d = AddedRulesDialog()
    assert d.table.rowCount() == 3
    d.table.selectRow(0)
    d.remove_rows()
    d.save()
    assert [r.en for r in user_rules.load()] == ['Same', '']


# --- stanza di Lingo

def test_albero_di_natale_sempre_intero(qapp, monkeypatch):
    """L'albero va da 15 a 385 pixel nell'immagine: a ogni altezza della finestra i suoi lati devono restare dentro."""
    import resource_rc  # noqa: F401
    from PySide6.QtGui import QImage, QPainter
    from widgets import room

    class Finto(QPainter):
        parti = []

        def drawPixmap(self, target, pixmap, source):
            self.parti.append((target, source))

    for h in (430, 700, 1000, 1400, 2100):
        image = QImage(204, h, QImage.Format.Format_RGB32)
        Finto.parti = []
        p = Finto(image)
        room.draw_room(p, room.CHRISTMAS, 204, h)
        p.end()
        assert all(s.left() <= 15 and s.right() >= 385 for _t, s in Finto.parti), h
        assert Finto.parti[0][0].top() == 0 and abs(Finto.parti[-1][0].bottom() - h) < 1      # nessun vuoto

def test_stanze_disegnate_e_immagini_proprie(qapp, tmp_path, monkeypatch):
    from PySide6.QtGui import QImage, QPainter
    import resource_rc  # noqa: F401
    from widgets import room
    monkeypatch.setattr(room, 'FOLDER', str(tmp_path / 'stanze'))
    viste = set()
    for name in room.ROOMS:
        for h in (430, 1400):
            image = QImage(204, h, QImage.Format.Format_RGB32)
            image.fill(0)
            p = QPainter(image)
            room.draw_room(p, name, 204, h)
            p.end()
            viste.add(bytes(image.constBits()))
    assert len(viste) == len(room.ROOMS) * 2
    foto = tmp_path / 'mia.png'
    QImage(50, 50, QImage.Format.Format_RGB32).save(str(foto))
    assert [room.add_image(str(foto)), room.add_image(str(foto))] == ['mia.png', 'mia (2).png']
    assert set(room.own_images()) == {'mia.png', 'mia (2).png'}
    (tmp_path / 'finta.png').write_text('non sono una immagine')
    with pytest.raises(ValueError):
        room.add_image(str(tmp_path / 'finta.png'))


def test_lingo_sta_nella_sua_stanza(qapp, tmp_path, monkeypatch):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    from test_assistente import distruggi, prepara_stato
    from windows import assistant_glue
    from windows.main_window import MainWindow
    monkeypatch.setattr(assistant_glue, '_keep', lambda thread: None)
    config.set_value('update', 'check', False)
    prepara_stato()
    w = MainWindow()
    try:
        w.show()
        QTest.qWait(30)
        lingo, stanza = w.assistant, w.room
        assert stanza.isVisible() and stanza.geometry().contains(lingo.geometry())
        dove = lingo.pos()
        for _ in range(3000):                               # quasi due minuti: non se ne va mai in giro
            lingo.tick()
        assert lingo.pos() == dove and not lingo.walking
        w.resize(1300, 800)
        QTest.qWait(30)
        assert stanza.geometry().contains(lingo.geometry()) and lingo.pos() != dove

        lingo.move(lingo.pos() + QPoint(-6, -30))           # spostato di poco: torna al suo posto
        w.assistant_moved()
        assert w.in_room() and stanza.geometry().contains(lingo.geometry())
        largo = w.tableview.width()
        lingo.move(300, 200)                                # portato fuori dall'utente: libero, ma la stanza resta
        w.assistant_moved()
        QTest.qWait(30)
        assert not w.in_room() and stanza.isVisible() and lingo.pos() == QPoint(300, 200) and w.tableview.width() == largo
        sotto = w.centralWidget().height() - lingo.y()
        w.resize(1300, 900)
        QTest.qWait(30)
        assert w.centralWidget().height() - lingo.y() == sotto      # non resta a mezz'aria allargando la finestra
        w.assistant_chosen('free')                          # dal menu: a casa
        QTest.qWait(30)
        assert w.in_room() and stanza.isVisible() and stanza.geometry().contains(lingo.geometry())
        w.room_choose('night')
        assert stanza.name == 'night' and config.value('assistant', 'room') == 'night'
        w.action_assistant.setChecked(False)
        w.assistant_hide_if_unchecked()
        assert not stanza.isVisible()
    finally:
        distruggi(w)


@pytest.mark.parametrize('modello', ['base', '3d'])
def test_lingo_libero_esce_e_rientra_nella_stanza(qapp, tmp_path, monkeypatch, modello):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    from engines import robots
    from test_assistente import distruggi, prepara_stato
    from test_assistenti import pacchetto
    from windows import assistant_glue
    from windows.main_window import MainWindow
    monkeypatch.setattr(assistant_glue, '_keep', lambda thread: None)
    monkeypatch.setattr(robots, 'FOLDER', str(tmp_path / 'assistenti'))
    config.set_value('update', 'check', False)
    config.set_value('assistant', 'place', 'room')
    config.set_value('assistant', 'still', False)
    prepara_stato()
    w = MainWindow()
    try:
        w.resize(1300, 800)
        w.show()
        QTest.qWait(30)
        lingo, stanza = w.assistant, w.room
        lingo._QAssistant__timer.stop()                     # il tempo lo fa passare la prova
        lingo.quiet = True
        if modello == '3d':
            lingo.set_robot(robots.install(pacchetto(tmp_path / 'a.zip')))
            QTest.qWait(30)                                 # la stanza si allarga e la finestra si risistema
        posto = lingo.pos()
        w.assistant_free(True)
        lingo.bubble.stop()
        assert lingo.visiting and lingo.pos() == posto and stanza.isVisible()
        rientri = uscite = 0
        prima = True
        for _ in range(60000):                              # circa mezz'ora
            lingo.tick()
            assert stanza.isVisible()
            if lingo.visiting:
                assert lingo.pos() == posto and lingo.pose.grounded          # sempre coi piedi sul pavimento
            elif not lingo.walking:
                assert not lingo.inside_den() and not lingo.pose.grounded    # in giro si ferma fuori, mai a meta'
            rientri += lingo.visiting and not prima
            uscite += prima and not lingo.visiting
            prima = lingo.visiting
        assert rientri >= 3 and uscite >= 3 and not w.in_room()

        lingo.go_home()
        w.resize(1100, 700)                                 # la finestra cambia mentre rientra
        QTest.qWait(30)
        for _ in range(2000):
            if lingo.visiting:
                break
            lingo.tick()
        assert lingo.visiting and stanza.geometry().contains(lingo.geometry())
        w.resize(1300, 800)                                 # e mentre si riposa
        QTest.qWait(30)
        assert lingo.pos() == posto

        lingo.move(200, 100)                                # trascinato fuori, poi rimesso dentro
        lingo.visiting = False
        w.assistant_moved()
        assert not lingo.visiting and lingo.pos() == QPoint(200, 100)
        lingo.move(posto + QPoint(10, -80))
        w.assistant_moved()
        assert lingo.visiting and lingo.pos() == posto and not w.in_room()
        lingo.still = True
        for _ in range(3000):
            lingo.tick()
        assert lingo.pos() == posto                         # "resta fermo" vale anche da libero
    finally:
        config.set_value('assistant', 'place', 'room')
        config.set_value('assistant', 'still', False)
        distruggi(w)


def test_traduzione_gia_nel_file_e_da_convalidare(tmp_path):
    from packer.dbpf import DbpfPackage
    from packer.resource import ResourceID
    from packer.stbl import Stbl
    from singletons.state import app_state
    from storages.dictionaries import DictionariesStorage
    from storages.packages import PackagesStorage
    from utils.constants import FLAG_TRANSLATED, FLAG_UNVALIDATED
    config.set_value('dictionaries', 'dictpath', str(tmp_path))
    app_state.set_packages_storage(PackagesStorage())
    app_state.set_dictionaries_storage(DictionariesStorage())
    eng = ResourceID(group=0x80000000, type=0x220557DA, instance=0x00AABBCCDDEEFF11)
    ita = ResourceID(group=0x80000000, type=0x220557DA, instance=0x0BAABBCCDDEEFF11)
    path = str(tmp_path / 'mod.package')
    with DbpfPackage.write(path) as out:
        for rid, testi in ((eng, ('Open', 'Close')), (ita, ('Apri', 'Close'))):
            assert rid.language == ('ENG_US' if rid is eng else 'ITA_IT')
            tabella = Stbl(rid=rid)
            for n, testo in enumerate(testi, 1):
                tabella.add(n, testo)
            out.put(rid, tabella.binary)
    app_state.packages_storage.load(path)
    assert [(i.translate, i.flag) for i in app_state.packages_storage.items()] == [('Apri', FLAG_TRANSLATED), ('Close', FLAG_UNVALIDATED)]


def test_aggiungi_precompila_sempre_la_traduzione_della_riga(qapp):
    from windows.teach_dialog import GLOSSARY, RULES, TeachDialog
    righe = [Riga('{1.String}: No', '{1.String}: No'), Riga('Lot', 'Lotto'), Riga('OK', 'OK'),
             Riga('SimSim Online Store', 'SimSim Online Store'), Riga('{0.String} (5)', '{0.String} (5)')]
    for mode in (RULES, GLOSSARY):
        d = TeachDialog(righe, mode)
        assert [(d.cell(r, 0), d.cell(r, 1)) for r in range(5)] == [(r.source, r.translate) for r in righe]
    d = TeachDialog(righe[:1], RULES)
    d.save()
    assert user_rules.exact('{1.String}: No') == '{1.String}: No'
    assert rules.check_text('{1.String}: No', '{1.String}: No') == []


def test_parole_ambigue_di_un_file_di_regole_non_si_impongono_nelle_frasi(file_miei):
    config.set_value('translation', 'destination', 'GER_DE')
    (file_miei / 'regole.yaml').write_text(
        'lingua_destinazione: GER_DE\nglossario:\n  - {en: Lot, traduzione: Grundstück, maiuscole: esatte}\n'
        '  - {en: Wants, traduzione: Wünsche, maiuscole: esatte}\n  - {en: woohoo, traduzione: Techtelmechtel, maiuscole: esatte}\n',
        encoding='utf-8')
    assert obey.missing_terms('She wants a lot of money', 'Sie möchte viel Geld') == []
    assert [e.en for e in obey.missing_terms('Empty Lot', 'Leerer Platz')] == ['Lot']
    assert [e.en for e in obey.missing_terms('WooHoo', 'Sex')] == ['woohoo']


def test_termini_tedeschi_consigliati_ma_non_obbligatori():
    p = prompt.build_system_prompt(destination='GER_DE')
    assert 'Techtelmechtel' in p and 'Gesicht am Waschbecken waschen' in p and 'MANDATORY GLOSSARY' not in p
    assert 'Techtelmechtel' not in prompt.build_system_prompt(destination='FRE_FR')


# ---------- il nuovo tentativo con i termini del glossario non deve riportare la frase in inglese

FRASE = 'Copperkettle connects Sims who want company. Look for Copperkettle!'
BUONA = 'Copperkettle mette in contatto Sim che cercano compagnia. Cerca Copperkettle!'


def test_ia_che_al_secondo_giro_ripete_l_inglese_resta_la_traduzione_buona():
    import json
    from engines.ai_base import AiEngine, Completion
    voce('Copperkettle', 'Bollitore di Rame')

    class Ripete(AiEngine):
        name = 'Ripete'

        def complete(self, system_prompt, user_message):
            inviati = json.JSONDecoder().raw_decode(user_message)[0]
            risposta = {k: BUONA if v == FRASE else v for k, v in inviati.items()}   # il testo ritoccato torna tale e quale
            return Completion(200, json.dumps(risposta), 1, 1, 'stop')

    r = Ripete().translate_texts([FRASE])
    assert r.translations[FRASE] == BUONA
    assert any('Bollitore di Rame' in w for w in r.warnings[FRASE])


def test_traduttore_automatico_che_ripete_l_inglese_resta_la_prima_traduzione():
    voce('Copperkettle', 'Bollitore di Rame')
    response = engines._obey_retry(
        FRASE, engines.Response(200, BUONA),
        lambda testo: engines.Response(200, testo if 'Bollitore' in testo else BUONA))
    assert response.text == BUONA
    assert response.warnings


# ---------- frasi fatte solo di tag di genere: {M0.frase}{F0.frase} va tradotta, non è un codice

SOLO_GENERE = '{M0.Get inside them}{F0.Take them inside you}'


def test_frase_tutta_nei_tag_di_genere_ha_parole_da_tradurre():
    assert obey.without_engine(SOLO_GENERE) is None
    assert obey.left_as_is(SOLO_GENERE, SOLO_GENERE)
    assert obey.without_engine('{M0.o}{F0.a} {0.SimFirstName}') == '{M0.o}{F0.a} {0.SimFirstName}'


def test_traduttore_automatico_traduce_dentro_i_tag_di_genere(monkeypatch):
    italiano = {'Get inside them': 'Entra dentro di loro', 'Take them inside you': 'Prendili dentro di te'}
    google = engines.ENGINES['google']
    monkeypatch.setattr(google, 'translate', lambda testo: engines.Response(200, italiano[testo]))
    response = engines.translate('google', SOLO_GENERE)
    assert response.text == '{M0.Entra dentro di loro}{F0.Prendili dentro di te}'


def test_dizionario_con_la_frase_di_genere_rimasta_in_inglese_non_vale():
    r = memory.lookup([SOLO_GENERE], search=lambda t: [SOLO_GENERE], ready=lambda: True)
    assert r.to_translate == [SOLO_GENERE]
