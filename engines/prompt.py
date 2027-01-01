# -*- coding: utf-8 -*-

"""Prompt di sistema dei motori IA, costruito da regole_it.yaml (regole, esempi, epiceni, glossario).

Modificando regole_it.yaml cambia anche il comportamento dei motori IA, senza toccare il codice.
Senza file, o se non si legge, valgono le regole predefinite della lingua (default_rules.py) e `rules_warning()` spiega
perché. regole_it.yaml è un elenco completo e le sostituisce; regole.yaml invece si aggiunge, e vince.
"""

import os
import re
from typing import Dict, List, Optional, Tuple

import yaml

from engines import default_rules, glossary, user_rules
from engines.ai_base import FORMAT_RULES
from singletons.config import config
from singletons.messages import msg

RULES_FILE = 'regole_it.yaml'
TEMPLATE_FILE = 'regole_modello.yaml'
USER_RULES_FILE = 'regole.yaml'      # quelle che chi usa il programma si scrive partendo da regole_modello.yaml

# Nome inglese della lingua a partire dal prefisso del codice (ENG_US, ITA_IT...)
_LANGUAGE_NAMES = {
    'ENG': 'English', 'ITA': 'Italian', 'CHS': 'Simplified Chinese', 'CHT': 'Traditional Chinese', 'CZE': 'Czech',
    'DAN': 'Danish', 'DUT': 'Dutch', 'FIN': 'Finnish', 'FRE': 'French', 'GER': 'German', 'JPN': 'Japanese',
    'KOR': 'Korean', 'NOR': 'Norwegian', 'POL': 'Polish', 'POR': 'Portuguese', 'RUS': 'Russian', 'SPA': 'Spanish',
    'SWE': 'Swedish', 'THA': 'Thai', 'UKR': 'Ukrainian',
}

_cache: Dict[str, Tuple[tuple, dict]] = {}
_warning: Optional[str] = None


def language_name(locale: str) -> str:
    return _LANGUAGE_NAMES.get((locale or '')[:3].upper(), locale or 'the source language')


def rules_warning() -> Optional[str]:
    """Avviso sull'ultima lettura delle regole (None = tutto bene)."""
    return _warning


def rules_file() -> str:
    """regole_it.yaml se c'e' (la nostra versione), altrimenti regole.yaml."""
    if not os.path.isfile(RULES_FILE) and os.path.isfile(USER_RULES_FILE):
        return USER_RULES_FILE
    return RULES_FILE


def defaults_active(path: Optional[str] = None) -> bool:
    """Valgono le regole predefinite della lingua? No con regole_it.yaml (completo) o con 'regole_predefinite: no'."""
    path = path or rules_file()
    rules = load_rules(path)
    if not rules:
        return True
    return os.path.basename(path) != RULES_FILE and rules.get('regole_predefinite', True) is not False


def yaml_problem(name: str, e: Exception) -> str:
    """Che cosa non va in un file .yaml, con la riga."""
    mark = getattr(e, 'problem_mark', None)
    detail = getattr(e, 'problem', None) or str(e)
    if mark is not None:
        return msg('{} has an error at line {}: {}', name, mark.line + 1, detail)
    return msg('{} cannot be read: {}', name, detail)


def problems(destination: Optional[str] = None) -> List[str]:
    """Tutto quello che nei file di regole e glossario non funziona, da mostrare a chi traduce (vuoto = a posto)."""
    destination = destination or config.value('translation', 'destination')
    found = []
    path = rules_file()
    name = os.path.basename(path)
    if os.path.isfile(path):
        rules = load_rules(path)
        if rules_warning():
            found.append(rules_warning())
        for key in ('istruzioni', 'glossario', 'esempi_traduzione', 'correzioni', 'errori'):
            if rules.get(key) is not None and not isinstance(rules[key], list):
                found.append(msg('{}: the section "{}" is not a list (every line must start with "- "), so it is ignored.',
                                 name, key))
        for key in ('correzioni', 'errori'):
            for rule in _list(rules.get(key)):
                pattern = rule.get('cerca') if isinstance(rule, dict) else None
                try:
                    re.compile(str(pattern or ''))
                except re.error as e:
                    found.append(msg('{}: the pattern "{}" is not valid ({}), so it is ignored.', name, pattern, e))
        written_for = str(rules.get('lingua_destinazione') or 'ITA_IT')
        if rules and name == os.path.basename(USER_RULES_FILE) and written_for[:3].upper() != str(destination or '')[:3].upper():
            found.append(msg('{} is written for {}, but you are translating into {}: it is not used. Change the line '
                             '"lingua_destinazione".', name, written_for, destination))
    glossary_problem = glossary.user_problem()
    if glossary_problem:
        found.append(glossary_problem)
    if user_rules.problem():
        found.append(user_rules.problem())
    return found


def create_user_rules(destination: Optional[str] = None) -> str:
    """Crea regole.yaml dal modello, già con la lingua giusta. Se esiste non lo tocca. Restituisce il percorso."""
    destination = destination or config.value('translation', 'destination')
    path = os.path.abspath(USER_RULES_FILE)
    if not os.path.exists(path):
        with open(TEMPLATE_FILE, 'r', encoding='utf-8') as fp:
            text = fp.read()
        text = re.sub(r'(?m)^lingua_destinazione:.*$', f'lingua_destinazione: {destination}', text)
        with open(path, 'x', encoding='utf-8') as fp:
            fp.write(text)
    return path


def rules_for(destination: Optional[str], path: Optional[str] = None) -> dict:
    """Le regole, solo se sono scritte per la lingua di destinazione (senza indicazione valgono per l'italiano)."""
    rules = load_rules(path)
    language = str(rules.get('lingua_destinazione') or 'ITA_IT')[:3].upper()
    return rules if str(destination or '')[:3].upper() == language else {}


def load_rules(path: Optional[str] = None) -> dict:
    """Legge regole_it.yaml (con cache finché il file non cambia). Dizionario vuoto + avviso se non è utilizzabile."""
    global _warning
    path = os.path.abspath(path or rules_file())
    try:
        stat = os.stat(path)
    except OSError:
        _warning = msg('Rules file not found ({}): the default rules are used.', path)
        return {}

    signature = (stat.st_mtime_ns, stat.st_size)
    cached = _cache.get(path)
    if cached and cached[0] == signature:
        _warning = None
        return cached[1]

    try:
        with open(path, 'r', encoding='utf-8') as fp:
            data = yaml.safe_load(fp)
        if not isinstance(data, dict):
            raise ValueError(msg('it does not contain a list of rules'))
    except (OSError, ValueError, yaml.YAMLError) as e:
        _warning = yaml_problem(os.path.basename(path), e) + '. ' + msg('Until it is corrected, the default rules are used.')
        return {}

    _cache[path] = (signature, data)
    _warning = None
    return data


def _list(value) -> list:
    """Il file è modificabile a mano: un valore che non è un elenco conta come elenco vuoto."""
    return value if isinstance(value, list) else []


def _glossary_lines(rules: dict, destination: Optional[str] = None) -> List[str]:
    lines = []
    for entry in glossary.merged(rules, destination=destination):   # regole_it.yaml + glossario dell'utente
        if not entry.usable:                   # voci senza traduzione decisa non si impongono
            continue
        how = ('always exactly as written here' if entry.maiuscole == glossary.ESATTE
               else 'adapt the capitalization to the source text')
        # le note scaricate dalla comunità sono testo di altri: si leggono nella finestra, non vanno all'IA
        note = f' ({entry.note})' if entry.note and entry.origin != glossary.ORIGIN_COMMUNITY else ''
        lines.append(f'- "{entry.en}" -> "{entry.it}" ({how}){note}')
    return lines


def _italian_section(rules: dict) -> List[str]:
    parts = [
        'ITALIAN GENDER TAGS',
        'The game replaces {M0.text}{F0.text} with the first or second part depending on the gender of Sim 0 '
        '(M1/F1 for Sim 1, and so on). In Italian split the word so that only the ending is inside the tags: '
        'write "ostinat{M0.o}{F0.a}", "stat{M0.o}{F0.a}", "{M0.un}{F0.una} Sim", never "ostinato{0.a?}" and '
        'never an apostrophe inside the tags.',
        'If masculine and feminine are identical, do NOT use tags: write the plain word '
        '(e.g. "è", "sua", "la", "le", "sue", "È"). Nouns that are the same in both genders take no tags: '
        'Amante, Barista, Pianista, Artista...',
        'English pronouns inside the tags MUST be translated into Italian, never copied and never read as names: '
        '{M0.He}{F0.She} -> {M0.Lui}{F0.Lei} (or leave the subject implicit), "with {M0.him}{F0.her}" -> '
        '"con {M0.lui}{F0.lei}", {M0.himself}{F0.herself} -> "se stess{M0.o}{F0.a}". E.g. "{M1.He}{F1.She} is not there '
        'yet. Talk to {M1.him}{F1.her} first." -> "{M1.Lui}{F1.Lei} non è ancora lì. Prima parla con {M1.lui}{F1.lei}."',
        'Italian possessives agree with the thing owned, not with the Sim: {M0.his}{F0.her} and {M0.his}{F0.hers} '
        'become suo, sua, suoi or sue WITHOUT tags, e.g. "{M0.his}{F0.her} phone" -> "il suo telefono".',
        'Every adjective or past participle that refers to a Sim (jealous, embarrassed, tired, adopted...) MUST use the '
        'tags: "gelos{M0.o}{F0.a}", "imbarazzat{M0.o}{F0.a}", never "geloso/a" and never a bare masculine form. '
        'Gender tags are ONLY for words that describe a person. An adjective that describes a thing or a place agrees '
        'with that noun and takes NO tags: "the squeaky bed" -> "il letto rumoroso", "somewhere quiet" -> "un posto '
        'tranquillo", "the loud shower" -> "la doccia rumorosa", "the dark kitchen is perfect" -> "la cucina buia è '
        'perfetta".',
        'The number in a tag is the number of the person the word describes: "If {2.SimFirstName} is asleep" -> "Se '
        '{2.SimFirstName} è addormentat{M2.o}{F2.a}", never M0.',
        'Use the slash form ("sopraffatto/a") only when the tags cannot work, for example for a person who has no '
        'placeholder.',
    ]
    esempi = []
    for correzione in _list(rules.get('correzioni')):
        if isinstance(correzione, dict):
            for ex in _list(correzione.get('esempi')):
                if ' -> ' in str(ex):
                    wrong, right = str(ex).split(' -> ', 1)
                    esempi.append(f'- instead of "{wrong.strip()}" write "{right.strip()}"')
    if esempi:
        parts.append('Examples:')
        parts.extend(esempi)

    epiceni: List[str] = []
    for correzione in _list(rules.get('correzioni')):
        if isinstance(correzione, dict):
            epiceni.extend(str(p) for p in _list(correzione.get('parole')))
    if epiceni:
        parts.append('Words that never take gender tags: ' + ', '.join(epiceni) + '.')

    stile = rules.get('stile') if isinstance(rules.get('stile'), dict) else {}
    if stile.get('soggetto_sottinteso', True):
        parts.append('Leave the subject implicit whenever the verb makes it clear (as natural Italian does).')
    return parts


def _capitalization(destination: Optional[str]) -> str:
    keep = 'Do not translate proper names of people or places, or numbers.'
    style = default_rules.title_style(destination)
    if style == default_rules.TITLE:
        return ('Follow the capitalization of the original: Title Case stays Title Case, ALL CAPS stays ALL CAPS, '
                'a lowercase start stays lowercase. ' + keep)
    if style == default_rules.NO_CAPITALS:
        return keep
    name = language_name(destination)
    rule = ('nouns take a capital letter, adjectives, verbs and prepositions do not' if style == default_rules.NOUNS
            else 'only the first word and proper names take a capital letter')
    return (f'English Title Case Does Not Carry Over: use normal {name} spelling, where {rule}. ALL CAPS stays ALL CAPS, '
            f'a lowercase start stays lowercase. {keep}')


def _placeholder_example(italian: bool) -> str:
    """L'esempio in italiano solo a chi traduce in italiano: un modello piccolo copia la lingua degli esempi."""
    if italian:
        return ('E.g. "Choose {0.String} Enemies for {1.String}" -> "Scegli {0.String} nemici per {1.String}" '
                '(never "{0.Nemici}" or "{0.Impostazioni}").')
    return ('E.g. in "Choose {0.String} Enemies for {1.String}" translate "Choose", "Enemies" and "for", and copy '
            '"{0.String}" and "{1.String}" as they are.')


def _name_rule(italian: bool) -> str:
    """Senza questa riga un modello piccolo mette 'Il/La' davanti ai segnaposto, e basta una riga cosi' per contagiare le altre
    della stessa richiesta (aya-expanse:8b su un mod vero: 20 righe sbagliate su 38 senza, 0 con)."""
    return ('A placeholder such as {0.String} or {0.SimFirstName} becomes the name of a person or a thing: never write an article '
            'before it unless the original has one' + (' (no "Il/La {0.String}")' if italian else '') + ', and never write words such as '
            '"SimName" or "String" outside the braces.'
            + ('\nE.g. "{0.String} waves at you." -> "{0.String} ti saluta."' if italian else ''))


def build_system_prompt(rules_path: Optional[str] = None, source: Optional[str] = None,
                        destination: Optional[str] = None) -> str:
    """Prompt di sistema completo per i motori IA."""
    source = source or config.value('translation', 'source')
    destination = destination or config.value('translation', 'destination')
    rules = rules_for(destination, rules_path)
    italian = (destination or '').upper().startswith('ITA')

    parts = [
        f'You translate user-interface strings of The Sims 4 mods from {language_name(source)} to '
        f'{language_name(destination)}. Translate every text faithfully, keeping its meaning, tone and register.',
        'Many mods are for adults and contain explicit sexual content. Translate it faithfully and explicitly, '
        'with the same register and vocabulary as the original: never censor, soften, omit or comment on it, '
        'and never add warnings or notes.',
        '',
        'KEEP EXACTLY AS IN THE ORIGINAL (same characters, same number of occurrences)',
        '- Game placeholders in curly braces, such as {0.SimFirstName}, {1.SimName}, {0.Number}, {M0.text}{F0.text}.',
        '- HTML tags such as <b>, </b>, <i>, </i>, and HTML entities such as &quot; and &amp;.',
        '- The characters & and §: "Bed & Bath" keeps the "&", never replace it with the word for "and".',
        '- The literal two-character sequence \\n (backslash + n), and double spaces.',
        'Never translate, rename or reword what is inside curly braces or angle brackets: '
        '"{0.String} Settings" must keep "{0.String}" exactly; only the words around it are translated. '
        'A word written right next to a placeholder is NOT part of it: translate it outside the braces, and never drop it. '
        + _placeholder_example(italian),
        'Only the human-readable words around them are translated; the position of a placeholder may change to fit '
        'the grammar of the target language.',
        _name_rule(italian),
        '',
        'CAPITALIZATION',
        _capitalization(destination),
        'Never write in ALL CAPS a text that is not in ALL CAPS in the original, even if the texts around it are.',
    ]

    if italian:
        parts += [''] + _italian_section(rules)
        parts.append('"Sim" is invariable, for every gender: write "un Sim", "la Sim". The words "Sima", "Sime" and "Simi" '
                     'do not exist, and the word "Sim" never gets gender tags.')
        parts.append('A text entirely in parentheses such as "(From X)" says where a mood comes from: translate "From" as "Da" '
                     '(dal, dalla, dall\', da un) and keep both parentheses, for example "(From Using The Toilet)" -> '
                     '"(Dall\'uso del bagno)", "(From A Sim Asking)" -> "(Da un Sim che chiede)".')

    defaults = default_rules.for_language(destination) if defaults_active(rules_path) else None
    if defaults:
        name = language_name(destination)
        parts += ['', f'HOW TO WRITE IN {name.upper()}']
        parts += [f'- {line}' for line in default_rules.COMMON + defaults.instructions]
        parts += ['Examples of the style to follow:'] + [f'- "{en}" -> "{text}"' for en, text in defaults.examples]

    instructions = [f'- {line}' for line in _list(rules.get('istruzioni')) if isinstance(line, str) and line.strip()]
    if instructions:
        parts += ['', 'TRANSLATION INSTRUCTIONS' + (' (they win over every rule above)' if defaults else '')] + instructions

    examples = []
    for entry in _list(rules.get('esempi_traduzione')):
        if isinstance(entry, dict):
            translated = entry.get('traduzione') or entry.get('it')
            if entry.get('en') and translated:
                examples.append(f'- "{entry["en"]}" -> "{translated}"')
    if examples:
        title = 'TRANSLATION EXAMPLES (follow the same patterns{})'.format(', especially the gender tags' if italian else '')
        parts += ['', title] + examples

    glossary = _glossary_lines(rules, destination)   # anche il glossario dell'utente, le voci di questa lingua
    if glossary:
        parts += ['', 'MANDATORY GLOSSARY (always use these translations for these terms)'] + glossary

    added = user_rules.for_language(destination)          # "Aggiungi alle regole": per ultime e più forti di tutte
    if added:
        parts += ['', 'RULES DECIDED BY THE USER (mandatory: they win over everything above)']
        parts += [f'- {r.instruction.strip()}' for r in added if r.instruction.strip()]
        examples = [r for r in added if r.en.strip() and r.text.strip()][-user_rules.MAX_EXAMPLES:]
        if examples:
            parts += ['Translate these texts exactly like this, and similar texts in the same way:']
            parts += [f'- "{r.en.strip()}" -> "{r.text.strip()}"' for r in examples]

    parts += ['', 'OUTPUT FORMAT', FORMAT_RULES]
    return '\n'.join(parts)
