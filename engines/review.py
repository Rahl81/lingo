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

from engines import http
from engines.ai_base import AiEngine, REFUSAL_FINISH_REASONS, REFUSED, looks_like_refusal, parse_json_object
from engines.placeholders import check_placeholders, repair_placeholders

MAX_PAIRS = 40          # coppie per richiesta: la revisione manda il doppio del testo di una traduzione
MAX_CHARS = 8000

REVIEW_INTRO = (
    'You are a proofreader reviewing existing translations of The Sims 4 mod strings. For each entry you receive '
    'the original text and its current translation. Check the translation against the original and the rules '
    'below, and fix ONLY real problems: wrong or missing meaning, grammar and agreement errors, missing or wrong '
    'gender tags, glossary terms not used, wrong capitalization, altered placeholders. Do NOT rewrite for style or '
    'taste: if the translation is acceptable, return it exactly unchanged. Never censor, soften or comment on '
    'explicit adult content. Keep every {placeholder}, <tag>, &entity; and \\n exactly as in the original. '
    'Never write gender with a slash (like "stanco/a"): use the gender tags described in the rules.\n')

REVIEW_EXAMPLES = (
    'REVIEW EXAMPLES\n'
    '- source "Welcome to the Slave Market", translation "Benvenuto al Mercato dei Gatti" -> wrong meaning, fix: '
    '{"translation": "Benvenuto al Mercato degli Schiavi", "reason": "Gatti non è la traduzione di Slave"}\n'
    '- source "Hello {0.SimFirstName}, how are you?", translation "Ciao {0.SimFirstName}, come stai?" -> correct, '
    'even if you would phrase it differently: {"translation": "Ciao {0.SimFirstName}, come stai?", "reason": ""}\n'
    '- source "You are tired", translation "Sei stanco" -> missing gender tags, fix: '
    '{"translation": "Sei stanc{M0.o}{F0.a}", "reason": "mancano i tag di genere"}\n')

REVIEW_FORMAT = (
    'You will receive a JSON object whose keys are string ids and whose values are objects with "source" (the '
    'original) and "translation" (the current translation). Reply with ONLY a JSON object with exactly the same '
    'keys, where each value is an object {"translation": "<corrected or unchanged translation>", "reason": '
    '"<one short sentence in Italian explaining what you changed, or an empty string if unchanged>"}. '
    'No markdown, no extra keys, never merge, split, skip or reorder entries.')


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


def review_prompt(rules_path: Optional[str] = None) -> str:
    """Regole e glossario del progetto (come per la traduzione), con il compito di revisione al posto del formato."""
    from engines.prompt import build_system_prompt
    base = build_system_prompt(rules_path)
    cut = base.rfind('\n\nOUTPUT FORMAT')
    if cut >= 0:
        base = base[:cut]
    return REVIEW_INTRO + '\n' + base + '\n\n' + REVIEW_EXAMPLES + '\nOUTPUT FORMAT\n' + REVIEW_FORMAT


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
                 max_pairs: int = MAX_PAIRS, max_chars: int = MAX_CHARS,
                 on_progress: Optional[Callable[[int, int], None]] = None,
                 should_stop: Optional[Callable[[], Optional[str]]] = None) -> ReviewResult:
    from engines.rules import fix_text      # import qui: rules importa moduli che importano questo

    system = system_prompt or review_prompt()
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
        why_stop = http.cancel_event.is_set() and 'Revisione interrotta.' or (should_stop() if should_stop else None)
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
                result.failed[group[0]] = REFUSED if refusal else 'risposta non leggibile (JSON non valido)'
                result.refused += refusal
                progress()
            continue

        for id_, (source, current) in ids.items():
            proposed, reason = _read(parsed.get(id_))
            if proposed is None or not proposed.strip():
                result.failed[(source, current)] = 'id mancante o risposta vuota'
                continue
            if proposed.strip() == current.strip():
                result.unchanged += 1
                continue
            proposed = fix_text(source, proposed)
            proposed = repair_placeholders(source, proposed)
            if looks_like_refusal(source, proposed):
                result.failed[(source, current)] = REFUSED
                result.refused += 1
                continue
            if _SLASH_GENDER.search(proposed) and not _SLASH_GENDER.search(current):
                result.failed[(source, current)] = 'proposta scartata: forma con la barra al posto dei tag di genere'
                continue
            problems = check_placeholders(source, proposed)
            if problems:
                result.failed[(source, current)] = 'proposta scartata, segnaposto alterati: ' + '; '.join(problems)
                continue
            if proposed.strip() == current.strip():
                result.unchanged += 1
                continue
            result.proposals.append(Proposal(source, current, proposed, reason))
        progress()
    return result
