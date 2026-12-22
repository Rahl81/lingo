# -*- coding: utf-8 -*-

"""Prompt di sistema dei motori IA, costruito da regole_it.yaml (regole, esempi, epiceni, glossario).

Modificando regole_it.yaml cambia anche il comportamento dei motori IA, senza toccare il codice.
Se il file manca o non si legge, si usa un prompt di base e `rules_warning()` spiega perché.
"""

import os
from typing import Dict, List, Optional, Tuple

import yaml

from engines import glossary
from engines.ai_base import FORMAT_RULES
from singletons.config import config

RULES_FILE = 'regole_it.yaml'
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
        _warning = f'File delle regole non trovato ({path}): uso regole di base.'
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
            raise ValueError('il file non contiene un elenco di regole')
    except (OSError, ValueError, yaml.YAMLError) as e:
        _warning = f'Impossibile leggere {os.path.basename(path)} ({e}): uso regole di base.'
        return {}

    _cache[path] = (signature, data)
    _warning = None
    return data


def _list(value) -> list:
    """Il file è modificabile a mano: un valore che non è un elenco conta come elenco vuoto."""
    return value if isinstance(value, list) else []


def _glossary_lines(rules: dict) -> List[str]:
    lines = []
    for entry in glossary.merged(rules):      # regole_it.yaml + glossario dell'utente
        if not entry.usable:                   # voci senza traduzione decisa non si impongono
            continue
        how = ('always exactly as written here' if entry.maiuscole == glossary.ESATTE
               else 'adapt the capitalization to the source text')
        note = f' ({entry.note})' if entry.note else ''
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
        'Every adjective or past participle that refers to a Sim (jealous, embarrassed, tired, adopted...) MUST use the '
        'tags: "gelos{M0.o}{F0.a}", "imbarazzat{M0.o}{F0.a}", never "geloso/a" and never a bare masculine form. '
        'Use the slash form ("sopraffatto/a") only when the tags cannot work, for example when the word is not about a Sim.',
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
        '- The literal two-character sequence \\n (backslash + n), and double spaces.',
        'Never translate, rename or reword what is inside curly braces or angle brackets: '
        '"{0.String} Settings" must keep "{0.String}" exactly (not "{0.Impostazioni}"); only the words around it are translated. '
        'A word written right next to a placeholder is NOT part of it: translate it outside the braces, '
        'e.g. "Choose {0.String} Enemies for {1.String}" -> "Scegli {0.String} nemici per {1.String}" '
        '(never "{0.Nemici}", and never drop the word).',
        'Only the human-readable words around them are translated; the position of a placeholder may change to fit '
        'the grammar of the target language.',
        '',
        'CAPITALIZATION',
        'Follow the capitalization of the original: Title Case stays Title Case, ALL CAPS stays ALL CAPS, '
        'a lowercase start stays lowercase. Do not translate proper names of people or places, or numbers.',
    ]

    if italian:
        parts += [''] + _italian_section(rules)

    instructions = [f'- {line}' for line in _list(rules.get('istruzioni')) if isinstance(line, str) and line.strip()]
    if instructions:
        parts += ['', 'TRANSLATION INSTRUCTIONS'] + instructions

    examples = []
    for entry in _list(rules.get('esempi_traduzione')):
        if isinstance(entry, dict):
            translated = entry.get('traduzione') or entry.get('it')
            if entry.get('en') and translated:
                examples.append(f'- "{entry["en"]}" -> "{translated}"')
    if examples:
        title = 'TRANSLATION EXAMPLES (follow the same patterns{})'.format(', especially the gender tags' if italian else '')
        parts += ['', title] + examples

    glossary = _glossary_lines(rules)         # anche il glossario dell'utente, in qualunque lingua
    if glossary:
        parts += ['', 'MANDATORY GLOSSARY (always use these translations for these terms)'] + glossary

    parts += ['', 'OUTPUT FORMAT', FORMAT_RULES]
    return '\n'.join(parts)
