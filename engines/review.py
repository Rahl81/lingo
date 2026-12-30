# -*- coding: utf-8 -*-

"""Revisione IA: un motore IA rilegge traduzioni già fatte e propone correzioni, mai applicate da sole.

Per ogni coppia (originale, traduzione attuale) il modello risponde con la traduzione corretta (o la stessa, se va
bene) e un breve motivo. Le proposte con segnaposto alterati o che sembrano un rifiuto vengono scartate. Il motore
usa le regole e il glossario di regole_it.yaml come per la traduzione; l'utente accetta o rifiuta riga per riga.
"""

import json
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import re

from engines import default_rules, http
from engines.ai_base import AiEngine, REFUSAL_FINISH_REASONS, refused_reason, looks_like_refusal, parse_json_object
from singletons.messages import msg
from engines.placeholders import check_placeholders, repair_placeholders, _GENDER_RE
from singletons.config import config

MAX_PAIRS = 40          # coppie per richiesta: la revisione manda il doppio del testo di una traduzione
SLOW_PAIRS = 4          # per i modelli sul proprio PC: con gruppi grandi saltano o scambiano le righe
MAX_CHARS = 8000

_INTRO = (
    'You are a proofreader reviewing existing translations of The Sims 4 mod strings into {language}. For each entry you '
    'receive the original text and its current translation. Check the translation against the original and the rules '
    'below, and fix ONLY real problems: wrong or missing meaning, grammar and agreement errors, {tags}'
    'glossary terms not used, wrong capitalization, altered placeholders. Do NOT rewrite for style or '
    'taste: if the translation is acceptable, return it exactly unchanged. Never censor, soften or comment on '
    'explicit adult content. Keep every {{placeholder}}, <tag>, &entity; and \\n exactly as in the original.')
_INTRO_TAGS = 'missing or wrong gender tags, '
_SLASH_ITALIAN = ' Never write gender with a slash (like "stanco/a"): use the gender tags described in the rules.'
_SLASH_OTHER = ' Never write gender with a slash: use the gender tags described in the rules.'

_FORMAT = (
    'You will receive a JSON object whose keys are string ids and whose values are objects with "source" (the '
    'original) and "translation" (the current translation). Reply with ONLY a JSON object with exactly the same '
    'keys, where each value is an object {{"source": "<the source of this same entry, copied exactly>", "translation": '
    '"<corrected or unchanged translation of that source>", "reason": "<one short sentence in {language} explaining what '
    'you changed, or an empty string if unchanged>"}}. No markdown, no extra keys, never merge, split, skip or reorder entries.')


_INTERFACE_LANGUAGES = {
    'it': 'Italian', 'en': 'English', 'de': 'German', 'fr': 'French', 'es': 'Spanish', 'pt': 'Brazilian Portuguese',
    'pl': 'Polish', 'ru': 'Russian', 'uk': 'Ukrainian', 'da': 'Danish', 'id': 'Indonesian', 'zh': 'Chinese'}


def _interface_language() -> str:
    """La lingua in cui chi usa il programma legge i motivi (es. 'German')."""
    return _INTERFACE_LANGUAGES.get(str(config.value('interface', 'language') or '')[:2].lower(), 'English')


def _answer(source: str, translation: str, reason: str = '') -> str:
    return json.dumps({'source': source, 'translation': translation, 'reason': reason}, ensure_ascii=False)


def _examples(destination: str) -> str:
    """Esempi nella lingua di destinazione, presi dalle regole predefinite (nessuno se non ci sono)."""
    if destination.upper().startswith('ITA'):
        why = _interface_language() == 'Italian'
        rows = (('Welcome to the Slave Market', 'Benvenuto al Mercato dei Gatti', 'wrong meaning, fix',
                 'Benvenuto al Mercato degli Schiavi', 'Gatti non è la traduzione di Slave' if why else 'Gatti means cats'),
                ('Hello {0.SimFirstName}, how are you?', 'Ciao {0.SimFirstName}, come stai?',
                 'correct, even if you would phrase it differently', 'Ciao {0.SimFirstName}, come stai?', ''),
                ('You are tired', 'Sei stanco', 'missing gender tags, fix', 'Sei stanc{M0.o}{F0.a}',
                 'mancano i tag di genere' if why else 'gender tags are missing'))
    else:
        rules = default_rules.for_language(destination)
        if not rules or len(rules.examples) < 3:
            return ''
        (settings, settings_t), _check, (reset, reset_t) = rules.examples[:3]
        rows = ((settings, settings_t, 'correct, even if you would phrase it differently', settings_t, ''),
                (reset, settings_t, 'it is the translation of another text, fix', reset_t, ''))
    return 'REVIEW EXAMPLES\n' + ''.join(
        f'- source "{s}", translation "{t}" -> {verdict}: {_answer(s, fixed, reason)}\n' for s, t, verdict, fixed, reason in rows)


@dataclass
class Proposal:
    source: str
    current: str
    proposed: str
    reason: str = ''


@dataclass
class ReviewResult:
    proposals: List[Proposal] = field(default_factory=list)
    unchanged: int = 0
    failed: Dict[Tuple[str, str], str] = field(default_factory=dict)    # (originale, attuale) -> motivo
    refused: int = 0
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    error: Optional[str] = None
    status_code: int = 200
    stopped: Optional[str] = None

    @property
    def done(self) -> int:
        return len(self.proposals) + self.unchanged


def review_prompt(rules_path: Optional[str] = None, destination: Optional[str] = None) -> str:
    """Regole e glossario del progetto (come per la traduzione), con il compito di revisione al posto del formato."""
    from engines.prompt import build_system_prompt, language_name
    destination = str(destination or config.value('translation', 'destination') or '')
    base = build_system_prompt(rules_path, destination=destination)
    cut = base.rfind('\n\nOUTPUT FORMAT')
    if cut >= 0:
        base = base[:cut]
    tags = uses_gender_tags(base)
    intro = _INTRO.format(language=language_name(destination), tags=_INTRO_TAGS if tags else '')
    if tags:
        intro += _SLASH_ITALIAN if destination.upper().startswith('ITA') else _SLASH_OTHER
    return '\n\n'.join(part for part in (
        intro, base, _examples(destination).strip(), 'OUTPUT FORMAT\n' + _FORMAT.format(language=_interface_language())) if part)


def uses_gender_tags(prompt: str) -> bool:
    """Le regole di questa lingua parlano dei tag di genere? In tedesco o inglese, per esempio, no."""
    return 'gender tags' in prompt.lower()


def make_groups(pairs: List[Tuple[str, str]], max_pairs: int = MAX_PAIRS, max_chars: int = MAX_CHARS):
    groups, current, chars = [], [], 0
    for pair in pairs:
        size = len(pair[0]) + len(pair[1])
        if current and (len(current) >= max_pairs or chars + size > max_chars):
            groups.append(current)
            current, chars = [], 0
        current.append(pair)
        chars += size
    if current:
        groups.append(current)
    return groups


# 'stanco/a', 'Schiavo/a': la forma con la barra non va usata (si usano i tag di genere)
_SLASH_GENDER = re.compile(r'\w/[aeo]\b', re.IGNORECASE)


def _key(text: str) -> str:
    return ' '.join(str(text or '').split()).lower()


def _misplaced(value, ids: Dict[str, Tuple[str, str]], id_: str, proposed: str) -> bool:
    """La risposta non è di questa riga? Il modello deve ricopiare l'originale: se non coincide (o manca) non ci si fida."""
    source, current = ids[id_]
    if len(ids) == 1:                               # una riga sola: non può averla scambiata, basta che non parli d'altro
        return isinstance(value, dict) and bool(value.get('source')) and _key(value['source']) != _key(source)
    if not isinstance(value, dict) or _key(value.get('source')) != _key(source):
        return True
    return any(_key(proposed) == _key(t) and _key(s) != _key(source) for k, (s, t) in ids.items() if k != id_)


def _read(value) -> Tuple[Optional[str], str]:
    """(traduzione, motivo) da un valore della risposta; il modello a volte risponde con la sola stringa."""
    if isinstance(value, str):
        return value, ''
    if isinstance(value, dict):
        translation = value.get('translation')
        reason = value.get('reason')
        return (translation if isinstance(translation, str) else None), (reason.strip() if isinstance(reason, str) else '')
    return None, ''


def review_pairs(engine: AiEngine, pairs: List[Tuple[str, str]], system_prompt: Optional[str] = None,
                 max_pairs: Optional[int] = None, max_chars: int = MAX_CHARS,
                 on_progress: Optional[Callable[[int, int], None]] = None,
                 should_stop: Optional[Callable[[], Optional[str]]] = None) -> ReviewResult:
    from engines import spending
    from engines.rules import fix_text      # import qui: rules importa moduli che importano questo

    system = system_prompt or review_prompt()
    max_pairs = max_pairs or (SLOW_PAIRS if engine.slow else MAX_PAIRS)
    tags = uses_gender_tags(system)
    result = ReviewResult()
    unique = [p for p in dict.fromkeys(pairs) if p[0].strip() and p[1].strip()]
    total = len(unique)

    def progress():
        if on_progress:
            on_progress(result.done + len(result.failed), total)

    def give_up(groups, why):
        for group in groups:
            for pair in group:
                result.failed.setdefault(pair, why)

    queue = deque(make_groups(unique, max_pairs, max_chars))
    while queue:
        group = queue.popleft()
        why_stop = http.cancel_event.is_set() and msg('Review stopped.') or (should_stop() if should_stop else None) \
            or spending.stop_reason(engine)
        if why_stop:
            result.stopped = why_stop
            give_up([group] + list(queue), why_stop)
            return result

        ids = {str(i + 1): pair for i, pair in enumerate(group)}
        message = json.dumps({k: {'source': s, 'translation': t} for k, (s, t) in ids.items()}, ensure_ascii=False)
        completion = engine.complete(system, message)
        result.calls += 1
        result.input_tokens += completion.input_tokens or 0
        result.output_tokens += completion.output_tokens or 0
        spending.charge(engine, completion)

        if completion.status_code != 200:
            if completion.status_code == http.CODICE_ANNULLATO:
                result.stopped = completion.text
            else:
                result.error, result.status_code = completion.text, completion.status_code
            give_up([group] + list(queue), completion.text)
            return result

        if completion.finish_reason in REFUSAL_FINISH_REASONS or (parsed := parse_json_object(completion.text)) is None:
            refusal = completion.finish_reason in REFUSAL_FINISH_REASONS
            if len(group) > 1:      # si divide a metà fino a isolare la riga che dà problemi
                mid = len(group) // 2
                queue.appendleft(group[mid:])
                queue.appendleft(group[:mid])
            else:
                result.failed[group[0]] = refused_reason() if refusal else msg('unreadable answer (invalid JSON)')
                result.refused += refusal
                progress()
            continue

        alone = []
        for id_, (source, current) in ids.items():
            proposed, reason = _read(parsed.get(id_))
            if proposed is not None and proposed.strip() == current.strip():
                result.unchanged += 1
                continue
            missing = proposed is None or not proposed.strip()
            if missing or _misplaced(parsed.get(id_), ids, id_, proposed):
                if len(ids) > 1:
                    alone.append([(source, current)])       # si richiede da sola: così non può finire su un'altra riga
                else:
                    result.failed[(source, current)] = msg('missing from the answer')
                continue
            proposed = fix_text(source, proposed)
            proposed = repair_placeholders(source, proposed)
            if looks_like_refusal(source, proposed):
                result.failed[(source, current)] = refused_reason()
                result.refused += 1
                continue
            if tags and _SLASH_GENDER.search(proposed) and not _SLASH_GENDER.search(current):
                result.failed[(source, current)] = msg('proposal discarded: slash form instead of the gender tags')
                continue
            problems = check_placeholders(source, proposed)
            if not tags and not _GENDER_RE.search(source + current):       # tag inventati in una lingua che non li usa
                problems += [msg('{} added or changed', tag) for tag in dict.fromkeys(_GENDER_RE.findall(proposed))]
            if problems:
                result.failed[(source, current)] = msg('proposal discarded, placeholders altered: {}', '; '.join(problems))
                continue
            if proposed.strip() == current.strip():
                result.unchanged += 1
                continue
            result.proposals.append(Proposal(source, current, proposed, reason))
        queue.extendleft(reversed(alone))
        progress()
    return result
