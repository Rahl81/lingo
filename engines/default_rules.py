# -*- coding: utf-8 -*-

"""Regole predefinite per ogni lingua del gioco, usate dai motori IA anche senza nessun file di regole.

Sono generiche: tono, maiuscole, parole composte, tag di genere ed esempi di frasi da menu. Quello che chi usa il programma
scrive in regole.yaml si aggiunge e vince. Gli esempi sono gli stessi per tutte le lingue: i modelli piccoli imparano più
da quelli che dalle regole.
"""

import re
from dataclasses import dataclass
from typing import Optional, Tuple

TITLE = 'title'            # Ogni Parola con la Maiuscola, come in inglese
SENTENCE = 'sentence'      # solo la prima parola
NOUNS = 'nouns'            # la prima parola e i sostantivi (tedesco)
NO_CAPITALS = 'none'       # scritture senza maiuscole

_SETTINGS = 'Advanced Relationship Settings'
_CHECK = 'Check to enable notifications. Uncheck to disable them.'
_RESET = 'Do you want to reset your settings?'
_TIRED = '{0.SimFirstName} is tired.'
_SWITCH = 'Attraction Hints Switch'


@dataclass(frozen=True)
class LanguageRules:
    titles: str
    instructions: Tuple[str, ...]
    examples: Tuple[Tuple[str, str], ...]


def _rules(titles, instructions, settings, check, reset, tired, switch, more=()) -> LanguageRules:
    return LanguageRules(titles, tuple(instructions), (
        (_SETTINGS, settings), (_CHECK, check), (_RESET, reset), (_TIRED, tired), (_SWITCH, switch)) + tuple(more))


def _gender(example: str, inside: str = 'only the ending') -> str:
    return (f'Adjectives and participles that agree with a Sim use the gender tags of the game, with {inside} inside: '
            f'"{example}" (M0/F0 = Sim 0, M1/F1 = Sim 1). If both forms are identical, no tags. Never write slash forms.')


_COMPOUNDS = 'Compound nouns are written as ONE word, without hyphens or spaces inside.'

RULES = {
    'GER': _rules(NOUNS, [
        'Address the player and the Sim informally with "du" (du, dich, dir, dein), never with "Sie".',
        'Compound nouns are written as ONE word: "Beziehungseinstellungen", not "Beziehungs-Einstellungen" or '
        '"Beziehungen Einstellungen". Use a hyphen only next to a proper name, an abbreviation or a foreign word '
        '("Sim-Archetyp", "UI-Optionen"). If a compound would be very long, rephrase it with a preposition: '
        '"Schalter für Beziehungseindrücke".',
        'Instructions on buttons and settings use the du-imperative ("Ändere", "Wähle", "Aktiviere"), never the '
        'Sie-imperative ("Ändern Sie", "Wählen Sie").',
        # Termini proposti da un utente tedesco: solo indicazioni, perché "lot", "wants" o "skill" hanno anche altri significati
        'Usual German terms of The Sims 4, only when the English word has this meaning in the game: woohoo = Techtelmechtel, '
        'whims = Launen, wants = Wünsche, fears = Ängste, moodlet = Moodlet, lot (the land) = Grundstück, household = Haushalt, '
        'Simoleons = Simoleons, toddler = Kleinkind, infant = Säugling, aspiration = Bestreben, trait = Merkmal, '
        'skill = Fähigkeit, Live Mode = Live-Modus. In ordinary sentences translate them normally ("a lot of" = "viel", '
        '"she wants" = "sie möchte").',
    ], 'Erweiterte Beziehungseinstellungen',
        'Aktivieren, um Benachrichtigungen einzuschalten. Deaktivieren, um sie auszuschalten.',
        'Möchtest du deine Einstellungen zurücksetzen?', '{0.SimFirstName} ist müde.', 'Schalter für Anziehungshinweise', more=(
            ('Wash Face at Sink', 'Gesicht am Waschbecken waschen'),
            ('Open {0.String} Settings', '{0.String}-Einstellungen öffnen'),
            ('Are you sure you want to delete this?', 'Bist du sicher, dass du das löschen möchtest?'),
            ('Enable Notifications', 'Benachrichtigungen aktivieren'))),
    'FRE': _rules(SENTENCE, [
        'Address the player and the Sim informally with "tu", never with "vous" (unless several people are addressed).',
        'Instructions on buttons and settings use the tu-imperative ("Ajuste", "Modifie", "Coche", "Décoche"), never the '
        'vous-imperative ("Ajustez", "Modifiez", "Cochez").',
        'Do not add hyphens between nouns: link them with "de", "du", "des" ("Paramètres de relation").',
        'Keep French accents, also on capital letters.',
        _gender('{M0.fatigué}{F0.fatiguée}', 'the whole word'),
    ], 'Paramètres de relation avancés', 'Coche pour activer les notifications. Décoche pour les désactiver.',
        'Veux-tu réinitialiser tes paramètres ?', '{0.SimFirstName} est {M0.fatigué}{F0.fatiguée}.',
        'Activation des indices d\'attirance'),
    'SPA': _rules(SENTENCE, [
        'Address the player and the Sim informally with "tú", never with "usted".',
        'Do not add hyphens between nouns: link them with "de" ("Ajustes de relación").',
        'Use the opening marks ¿ and ¡.',
        _gender('cansad{M0.o}{F0.a}'),
    ], 'Ajustes avanzados de relación', 'Marca para activar las notificaciones. Desmarca para desactivarlas.',
        '¿Quieres restablecer tus ajustes?', '{0.SimFirstName} está cansad{M0.o}{F0.a}.',
        'Activar pistas de atracción'),
    'POR': _rules(SENTENCE, [
        'Write Brazilian Portuguese and address the player and the Sim informally with "você".',
        'Do not add hyphens between nouns: link them with "de" ("Configurações de relacionamento").',
        _gender('cansad{M0.o}{F0.a}'),
    ], 'Configurações avançadas de relacionamento', 'Marque para ativar as notificações. Desmarque para desativá-las.',
        'Você quer redefinir suas configurações?', '{0.SimFirstName} está cansad{M0.o}{F0.a}.',
        'Ativar dicas de atração'),
    'ITA': _rules(TITLE, [
        'Address the player and the Sim informally with "tu", never with "Lei" or "voi" (unless several people are addressed).',
        'Do not add hyphens between nouns: link them with "di", "del", "delle" ("Impostazioni della Relazione").',
        'In titles, articles and prepositions stay lowercase.',
    ], 'Impostazioni Avanzate della Relazione', 'Seleziona per attivare le notifiche. Deseleziona per disattivarle.',
        'Vuoi ripristinare le tue impostazioni?', '{0.SimFirstName} è stanc{M0.o}{F0.a}.',
        'Attiva i Suggerimenti sull\'Attrazione'),
    'DUT': _rules(SENTENCE, [
        'Address the player and the Sim informally with "je" and "jouw", never with "u".',
        _COMPOUNDS + ' ("relatie-instellingen" keeps its hyphen only because two vowels would clash).',
    ], 'Geavanceerde relatie-instellingen', 'Vink aan om meldingen in te schakelen. Vink uit om ze uit te schakelen.',
        'Wil je je instellingen terugzetten?', '{0.SimFirstName} is moe.', 'Hints over aantrekkingskracht inschakelen'),
    'DAN': _rules(SENTENCE, [
        'Address the player and the Sim informally with "du", never with "De".', _COMPOUNDS + ' ("forholdsindstillinger")',
    ], 'Avancerede forholdsindstillinger', 'Markér for at slå meddelelser til. Fjern markeringen for at slå dem fra.',
        'Vil du nulstille dine indstillinger?', '{0.SimFirstName} er træt.', 'Slå hints om tiltrækning til'),
    'NOR': _rules(SENTENCE, [
        'Write Norwegian Bokmål and address the player and the Sim informally with "du".',
        _COMPOUNDS + ' ("forholdsinnstillinger")',
    ], 'Avanserte forholdsinnstillinger', 'Merk av for å slå på varsler. Fjern merket for å slå dem av.',
        'Vil du tilbakestille innstillingene dine?', '{0.SimFirstName} er sliten.', 'Slå på hint om tiltrekning'),
    'SWE': _rules(SENTENCE, [
        'Address the player and the Sim informally with "du", never with "ni".', _COMPOUNDS + ' ("relationsinställningar")',
    ], 'Avancerade relationsinställningar', 'Markera för att slå på aviseringar. Avmarkera för att stänga av dem.',
        'Vill du återställa dina inställningar?', '{0.SimFirstName} är trött.', 'Slå på tips om attraktion'),
    'FIN': _rules(SENTENCE, [
        'Address the player and the Sim informally in the second person singular ("sinä" forms), never with "te".',
        _COMPOUNDS + ' ("suhdeasetukset"; a hyphen only when the same vowel meets, as in "linja-auto")',
    ], 'Suhteiden lisäasetukset', 'Valitse ottaaksesi ilmoitukset käyttöön. Poista valinta poistaaksesi ne käytöstä.',
        'Haluatko palauttaa asetuksesi?', '{0.SimFirstName} on väsynyt.', 'Vetovoimavihjeet käyttöön'),
    'POL': _rules(SENTENCE, [
        'Address the player and the Sim informally in the second person singular ("ty" forms), never with "Pan/Pani".',
        'Do not add hyphens between nouns: use the genitive ("Ustawienia relacji").',
        _gender('{0.SimFirstName} jest zmęczon{M0.y}{F0.a}'),
    ], 'Zaawansowane ustawienia relacji', 'Zaznacz, aby włączyć powiadomienia. Odznacz, aby je wyłączyć.',
        'Czy chcesz zresetować swoje ustawienia?', '{0.SimFirstName} jest zmęczon{M0.y}{F0.a}.',
        'Włącz wskazówki dotyczące atrakcyjności'),
    'CZE': _rules(SENTENCE, [
        'Address the player and the Sim informally with "ty" forms, never with "vy".',
        'Do not add hyphens between nouns: use the genitive or an adjective ("Nastavení vztahů").',
        _gender('{0.SimFirstName} je unaven{M0.ý}{F0.á}'),
    ], 'Pokročilé nastavení vztahů', 'Zaškrtni, chceš-li zapnout oznámení. Zrušením zaškrtnutí je vypneš.',
        'Chceš obnovit své nastavení?', '{0.SimFirstName} je unaven{M0.ý}{F0.á}.', 'Zapnout nápovědy k přitažlivosti'),
    'RUS': _rules(SENTENCE, [
        'Address the player and the Sim informally with "ты", never with "вы" (unless several people are addressed).',
        'Do not add hyphens between nouns: use the genitive ("Настройки отношений").',
        _gender('{0.SimFirstName} {M0.устал}{F0.устала}', 'the whole word'),
    ], 'Расширенные настройки отношений', 'Отметь, чтобы включить уведомления. Сними отметку, чтобы отключить их.',
        'Хочешь сбросить свои настройки?', '{0.SimFirstName} {M0.устал}{F0.устала}.', 'Включить подсказки о влечении'),
    'JPN': _rules(NO_CAPITALS, [
        'Use the polite but friendly です/ます style for sentences, and short noun phrases for menus and buttons.',
        'Leave out pronouns such as あなた when they are not needed. Use Japanese punctuation (。、「」).',
        'Do not put spaces or hyphens between Japanese words.',
    ], '関係の詳細設定', 'チェックを入れると通知が有効になります。外すと無効になります。', '設定をリセットしますか？',
        '{0.SimFirstName}は疲れています。', '魅力ヒントの切り替え'),
    'KOR': _rules(NO_CAPITALS, [
        'Use the friendly polite 해요 style for sentences, and short noun phrases for menus and buttons.',
        'Leave out pronouns such as 당신 when they are not needed. Follow Korean spacing; do not use hyphens between nouns.',
        'After a placeholder write both particle forms, such as 이(가), 은(는), 을(를).',
    ], '고급 관계 설정', '선택하면 알림이 켜져요. 선택을 해제하면 꺼져요.', '설정을 초기화할까요?',
        '{0.SimFirstName}이(가) 피곤해해요.', '매력 힌트 켜기/끄기'),
    'CHS': _rules(NO_CAPITALS, [
        'Write Simplified Chinese only. Address the player with 你, never with 您.',
        'Use full-width Chinese punctuation (，。？！). Do not put spaces or hyphens between Chinese words.',
    ], '高级关系设置', '勾选以启用通知。取消勾选则将其关闭。', '你想重置设置吗？', '{0.SimFirstName}累了。', '吸引力提示开关'),
    'CHT': _rules(NO_CAPITALS, [
        'Write Traditional Chinese only, with the vocabulary used in Taiwan. Address the player with 你, never with 您.',
        'Use full-width Chinese punctuation (，。？！). Do not put spaces or hyphens between Chinese words.',
    ], '進階關係設定', '勾選以啟用通知。取消勾選則會將其關閉。', '你想重設設定嗎？', '{0.SimFirstName}累了。', '吸引力提示開關'),
}

COMMON = (
    'Write what a native speaker would read in the menus of a well translated game: short, natural and idiomatic, '
    'not word by word.',
    'Use the playful tone of the game, and the words that fit the topic of the mod: for example, real names of illnesses, '
    'symptoms and medicines in a healthcare mod, not literal translations.',
    'Never add hyphens that the original does not have, unless the spelling of the language requires them.',
)


def _key(destination: Optional[str]) -> str:
    return str(destination or '')[:3].upper()


def for_language(destination: Optional[str]) -> Optional[LanguageRules]:
    return RULES.get(_key(destination))


def title_style(destination: Optional[str]) -> str:
    """Come si scrivono in quella lingua i titoli inglesi con Tutte le Iniziali Maiuscole."""
    rules = for_language(destination)
    if rules:
        return rules.titles
    return {'UKR': SENTENCE, 'THA': NO_CAPITALS}.get(_key(destination), TITLE)


# 'Beziehungs-Einstellungen': la prima parte finisce con la s che in tedesco serve solo ad attaccare la parola dopo,
# quindi il trattino è di troppo. 'Woohoo-Optionen' o 'Beziehungs-Sim' restano come sono.
_GERMAN_SPLIT = re.compile(r'(?<![\w-])([A-ZÄÖÜ][a-zäöüß]{2,}(?:ungs|heits|keits|schafts|täts|ions|tums|kraft))-'
                           r'(?!Sims?\b)([A-ZÄÖÜ])(?=[a-zäöüß]+(?!\w))')


def fix(source: str, translation: str, destination: Optional[str]) -> str:
    """Correzioni certe, che non cambiano il senso: per ora i trattini inventati dentro le parole composte tedesche."""
    if _key(destination) == 'GER' and '-' in translation and '-' not in source:
        return _GERMAN_SPLIT.sub(lambda m: m.group(1) + m.group(2).lower(), translation)
    return translation
