# -*- coding: utf-8 -*-

"""Base comune dei motori IA.

Divide i testi in gruppi, li invia come JSON {id: testo}, legge la risposta, controlla che gli id tornino tutti
(né mancanti né in più) e rifà solo le stringhe fallite. Ogni motore concreto (Claude, OpenAI-compatibile...)
implementa solo `complete()`: come parlare con il proprio servizio.
"""

import json
import re
from abc import abstractmethod
from collections import deque, namedtuple
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set, Tuple

from engines import http
from engines.base import TranslationEngine, Response
from engines.casing import match_case
from singletons.messages import msg
from engines.placeholders import check_placeholders, repair_placeholders, repair_entities

# Risposta di una singola chiamata al servizio IA
Completion = namedtuple('Completion', 'status_code text input_tokens output_tokens finish_reason',
                        defaults=(0, 0, ''))

# Regole sul formato, da aggiungere sempre al prompt di sistema (le regole di traduzione le aggiunge il passo 5)
FORMAT_RULES = (
    'You will receive a JSON object whose keys are string ids and whose values are the texts to translate. '
    'Reply with ONLY a JSON object that has exactly the same keys, with the translated texts as values. '
    'No comments, no markdown, no extra keys. Never merge, split, skip or reorder entries. '
    'Keep every {placeholder}, <tag>, &entity; and \\n exactly as in the original.'
)

# Ultima risorsa, se il prompt completo non si può costruire
DEFAULT_SYSTEM_PROMPT = 'You are a professional game translator.\n' + FORMAT_RULES

MAX_ITEMS = 80        # stringhe per gruppo (il piano prevede 50-120)
MAX_CHARS = 10000     # caratteri per gruppo
SLOW_ITEMS = 10       # come sopra, per i modelli che girano sul proprio PC
SLOW_CHARS = 1500
MAX_ROUNDS = 3        # primo invio + 2 nuovi tentativi, solo sulle stringhe fallite


@dataclass
class BatchResult:
    translations: Dict[str, str] = field(default_factory=dict)       # testo originale -> traduzione
    failed: Dict[str, str] = field(default_factory=dict)             # testo originale -> motivo
    warnings: Dict[str, List[str]] = field(default_factory=dict)     # traduzioni accettate ma da rivedere
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0
    error: Optional[str] = None        # errore che ha fermato tutto (chiave non valida, servizio giù...)
    status_code: int = 200
    stopped: Optional[str] = None      # motivo dello stop richiesto (utente, tetto di spesa...)
    from_memory: Set[str] = field(default_factory=set)    # testi risolti dalla memoria di traduzione (nessuna API)
    ambiguous: Set[str] = field(default_factory=set)      # testi dalla memoria con più traduzioni note
    memory_summary: str = ''                              # riepilogo per il log
    refused: Set[str] = field(default_factory=set)        # testi che il servizio ha rifiutato di tradurre


def parse_json_object(text: str) -> Optional[dict]:
    """Estrae l'oggetto JSON da una risposta, anche se avvolta da ```json ... ``` o da testo/ragionamento."""
    if not text:
        return None
    t = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL | re.IGNORECASE).strip()
    t = re.sub(r'^```(?:json)?\s*|\s*```$', '', t, flags=re.IGNORECASE).strip()

    candidates = [t]
    if '{' in t and '}' in t:
        candidates.append(t[t.index('{'):t.rindex('}') + 1])
    for c in candidates:
        try:
            value = json.loads(c)
        except ValueError:
            continue
        if isinstance(value, dict):
            return value
    return None


_ENTRY = re.compile(r'"\d+"\s*:\s*"')      # inizio di una voce nella risposta: "12": "

def echo_note() -> str:
    """Da aggiungere quando si richiedono righe tornate identiche all'originale."""
    from engines.prompt import language_name
    from singletons.config import config
    language = language_name(config.value('translation', 'destination'))
    return (f'\n\nYour previous answer copied the original text. Translate every value into {language} now: '
            'names of dishes, objects and actions too. Do not return the original text unchanged.')


def leftover_note(words) -> str:
    return ('\n\nYour previous answer left these English words untranslated: ' + ', '.join(sorted(words))
            + '. Translate the whole text, these words too.')


def things_note(found) -> str:
    return ('\n\nYour previous answer put gender tags on words that describe a thing or a place, not a person: '
            + ', '.join(sorted(set(found))) + '. Write those words without tags, agreeing with their noun '
            '("il letto rumoroso", "un posto tranquillo"). Keep the tags only on words about a person.')


REFUSAL_FINISH_REASONS = ('refusal', 'content_filter')


def refused_reason() -> str:
    return msg('refused by the service')


# Frasi con cui un modello "si tira indietro" invece di tradurre
_REFUSAL_START = re.compile(
    r"^\W*(i('m| am)? (sorry|unable)|i can(no|')t|i won't|sorry\b|as an ai\b|"
    r"mi dispiace|mi spiace|non posso|non sono in grado|purtroppo non)", re.IGNORECASE)


def looks_like_refusal(source: str, value: str) -> bool:
    """La 'traduzione' è in realtà un rifiuto (e l'originale non diceva lo stesso)."""
    return bool(_REFUSAL_START.match(value)) and not _REFUSAL_START.match(source)


def make_groups(texts: List[str], max_items: int = MAX_ITEMS, max_chars: int = MAX_CHARS) -> List[List[str]]:
    groups: List[List[str]] = []
    current: List[str] = []
    chars = 0
    for text in texts:
        if current and (len(current) >= max_items or chars + len(text) > max_chars):
            groups.append(current)
            current, chars = [], 0
        current.append(text)
        chars += len(text)
    if current:
        groups.append(current)
    return groups


def repair_brackets(source: str, value: str) -> str:
    """Una frase tutta tra parentesi che torna con parentesi raddoppiate, '((Del bagno)', o con ornamenti che
    l'originale non ha, '(- Del bagno -)' e '($Del bagno$)', si rimette a posto."""
    s, v = source.strip(), value.strip()
    if '*' not in s and '*' in v:                       # grassetto e corsivo "da chat" che il modello aggiunge
        v = v.replace('**', '').strip()
        if len(v) > 2 and v.startswith('*') and v.endswith('*'):
            v = v[1:-1].strip()
        value = v
    if '}' not in s:
        v = v.rstrip('}')                   # la graffa del JSON finita dentro il testo
    if not (s.startswith('(') and s.endswith(')') and s.count('(') == 1 and s.count(')') == 1):
        return value
    if v and '(' not in v and ')' not in v:
        return f'({v})'                            # parentesi sparite: l'originale era tutto tra parentesi
    if not (v.startswith('(') and v.endswith(')')):
        return value
    inner = v.lstrip('(').rstrip(')').strip()
    if '(' in inner or ')' in inner:
        return value
    words = s[1:-1].strip()
    for mark in '-–—$*~_':
        if words and mark not in (words[0], words[-1]) and inner.startswith(mark) and inner.endswith(mark):
            inner = inner.strip(mark).strip()
    return f'({inner})'


def _check_value(value) -> Tuple[Optional[str], Optional[str]]:
    """(motivo del problema, valore pulito). Un solo dei due è None."""
    if value is None:
        return msg('missing from the answer'), None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str):
        return msg('not valid in the answer'), None
    if not value.strip():
        return msg('empty translation'), None
    return None, value


class AiEngine(TranslationEngine):
    """Motore IA: traduce gruppi di stringhe con un modello linguistico."""

    # I modelli IA conservano i segnaposto meglio se li vedono davvero: niente (0), (1)... come per Google
    protects_placeholders = False

    # Pausa minima tra due chiamate al servizio
    min_interval = 0.3

    def system_prompt(self) -> str:
        """Prompt con le regole di regole_it.yaml e il glossario (se il file non si legge: regole di base)."""
        from engines.prompt import build_system_prompt  # import qui: prompt.py importa questo modulo
        return build_system_prompt()

    # Modello sul proprio PC: gruppi piccoli, così i risultati arrivano poco alla volta e lo Stop perde poco lavoro
    slow = False

    @property
    def group_items(self) -> int:
        return SLOW_ITEMS if self.slow else MAX_ITEMS

    @property
    def group_chars(self) -> int:
        return SLOW_CHARS if self.slow else MAX_CHARS

    def complete_group(self, system_prompt: str, user_message: str,
                       on_text: Optional[Callable[[str], None]] = None) -> Completion:
        """Come complete(), ma chi può leggere la risposta mentre arriva la passa man mano a `on_text`."""
        return self.complete(system_prompt, user_message)

    @abstractmethod
    def complete(self, system_prompt: str, user_message: str) -> Completion:
        """Una chiamata al servizio. Restituisce Completion(200, testo, ...) oppure un codice d'errore e messaggio."""

    def translate_texts(self, texts: List[str], system_prompt: Optional[str] = None,
                        max_items: Optional[int] = None, max_chars: Optional[int] = None, max_rounds: int = MAX_ROUNDS,
                        on_progress: Optional[Callable[[int, int], None]] = None,
                        should_stop: Optional[Callable[[], Optional[str]]] = None,
                        common: Optional[Set[str]] = None) -> BatchResult:
        from engines import obey, spending, leftover, things   # qui: obey passa da prompt.py, che importa questo modulo
        from singletons.config import config
        common = (common or set()) | leftover.common_words(texts)
        system = system_prompt or self.system_prompt()
        max_items, max_chars = max_items or self.group_items, max_chars or self.group_chars
        result = BatchResult()

        unique = list(dict.fromkeys(texts))
        pending = []
        for text in unique:
            decided = obey.without_engine(text) if text.strip() else text   # vuoti, solo codici, o già decisi dall'utente
            if decided is None:
                pending.append(text)
            else:
                result.translations[text] = decided
        total = len(unique)

        reasons: Dict[str, str] = {}
        candidates: Dict[str, Tuple[str, List[str]]] = {}  # traduzioni con segnaposto alterati, tenute di riserva
        group_items = max_items
        ignored: Set[str] = set()             # testi in cui il modello non ha usato il glossario
        copied: Set[str] = set()              # testi tornati identici all'originale
        half: Dict[str, List[str]] = {}       # testi con parole inglesi rimaste dentro la traduzione
        tagged: Dict[str, List[str]] = {}     # testi con il maschile/femminile messo su una cosa
        italian = str(config.value('translation', 'destination') or '').upper().startswith('ITA')

        def progress():
            if on_progress:
                on_progress(len(result.translations), total)

        def arriving(text: str):
            # risposta a metà: le voci complete sono quelle seguite da un'altra (l'ultima è ancora in arrivo)
            if on_progress:
                ready = max(0, len(_ENTRY.findall(text)) - 1)
                on_progress(min(total, len(result.translations) + ready), total)

        def stop_reason() -> Optional[str]:
            if http.cancel_event.is_set():
                return msg('Translation stopped.')
            return (should_stop() if should_stop else None) or spending.stop_reason(self)

        def give_up(remaining: List[str], why: str):
            for t in remaining:
                if t not in result.translations:
                    result.failed[t] = reasons.get(t) or why

        for round_number in range(1, max_rounds + 1):
            if not pending:
                break
            last_round = round_number == max_rounds
            retry: List[str] = []
            shrink = False

            # le righe ricopiate si richiedono a parte, con la nota; un modello sul PC in gruppo le confonde: una alla volta
            again = copied | set(half) | set(tagged)
            alone = 1 if self.slow or last_round else group_items
            queue = deque(make_groups([t for t in pending if t not in again], group_items, max_chars)
                          + make_groups([t for t in pending if t in copied], alone, max_chars)
                          + make_groups([t for t in pending if t in half and t not in copied], alone, max_chars)
                          + make_groups([t for t in pending if t in tagged and t not in half and t not in copied],
                                        alone, max_chars))
            while queue:
                group = queue.popleft()
                rest = [t for g in queue for t in g]
                why_stop = stop_reason()
                if why_stop:
                    result.stopped = why_stop
                    give_up(group + rest + retry, why_stop)
                    progress()
                    return self._finish(result, candidates)

                ids = {str(i + 1): text for i, text in enumerate(group)}
                completion = self.complete_group(system, json.dumps(
                    {i: obey.with_terms(t) if t in ignored else t for i, t in ids.items()}, ensure_ascii=False)
                    + obey.reminder() + (echo_note() if group[0] in copied else '')
                    + (leftover_note({w for t in group for w in half[t]}) if group[0] in half and group[0] not in copied else '')
                    + (things_note([w for t in group for w in tagged[t]]) if group[0] in tagged and group[0] not in copied else ''),
                    arriving)
                result.calls += 1
                result.input_tokens += completion.input_tokens or 0
                result.output_tokens += completion.output_tokens or 0
                spending.charge(self, completion)

                if completion.status_code == http.CODICE_ANNULLATO:
                    result.stopped = completion.text
                    give_up(group + rest + retry, completion.text)
                    return self._finish(result, candidates)

                if completion.status_code != 200:
                    result.error = completion.text
                    result.status_code = completion.status_code
                    give_up(group + rest + retry, completion.text)
                    return self._finish(result, candidates)

                if completion.finish_reason in REFUSAL_FINISH_REASONS:
                    # Il servizio ha rifiutato il gruppo: si divide a metà fino a isolare la stringa colpevole,
                    # così le altre vengono tradotte normalmente
                    if len(group) > 1:
                        mid = len(group) // 2
                        queue.appendleft(group[mid:])
                        queue.appendleft(group[:mid])
                    else:
                        result.refused.add(group[0])
                        result.failed[group[0]] = refused_reason()
                        progress()
                    continue

                parsed = parse_json_object(completion.text)
                if parsed is None:
                    # Risposta illeggibile (spesso troncata perché troppo lunga): si rifà con gruppi più piccoli
                    for text in group:
                        reasons[text] = msg('unreadable answer (invalid JSON)')
                    retry.extend(group)
                    shrink = shrink or len(group) > 1
                    continue

                for id_, text in ids.items():
                    problem, value = _check_value(parsed.get(id_))
                    if problem:
                        reasons[text] = problem
                        retry.append(text)
                        continue

                    from engines import genders
                    from engines.rules import fix_text, _untranslated  # qui: rules importa moduli che importano questo
                    value = match_case(text, fix_text(text, repair_brackets(text, value)))   # prima i tag di genere, poi le maiuscole
                    if looks_like_refusal(text, value):
                        result.refused.add(text)   # 'Non posso tradurre questo...': non è una traduzione
                        result.failed[text] = refused_reason()
                        continue

                    if text in ignored and obey.echoed(text, value):
                        # ha ripetuto l'inglese con i termini dentro: vale la traduzione di prima
                        retry.append(text)
                        ignored.discard(text)
                        continue

                    if not last_round and _untranslated(text, value):
                        candidates[text] = (value, [])
                        copied.add(text)
                        retry.append(text)
                        continue

                    value = repair_entities(text, value)      # &amp; & simili: si rimettono in silenzio
                    repaired = repair_placeholders(text, value)
                    note = []
                    if repaired != value:
                        value = repaired
                        note = [msg('the model had changed a placeholder: restored, check the sentence')]

                    issues = check_placeholders(text, value)
                    if issues and not last_round:
                        reasons[text] = msg('placeholders altered: {}', '; '.join(issues))
                        candidates[text] = (value, issues)
                        retry.append(text)
                        continue
                    disobeyed = obey.problems(text, value)
                    if disobeyed and not last_round:      # si rifà con i termini del glossario già scritti nel testo
                        reasons[text] = '; '.join(disobeyed)
                        candidates[text] = (value, issues + disobeyed)
                        ignored.add(text)
                        retry.append(text)
                        continue
                    alone = genders.problems(value, source=text)
                    if alone and not last_round:          # 'gelos{M0.o}' senza il femminile, e non si sa quale sia
                        reasons[text] = '; '.join(alone)
                        candidates[text] = (value, issues + disobeyed + alone)
                        retry.append(text)
                        continue
                    if issues:
                        whole = self._in_pieces(text, system)
                        if whole and not check_placeholders(text, whole):
                            value, issues = whole, []
                            disobeyed = obey.problems(text, value)
                            note = [msg('translated in pieces to keep the codes: check the sentence')] if obey.many_pieces(text) else []

                    issues = issues + disobeyed + genders.problems(value, source=text)
                    english = leftover.left(text, value, common)
                    on_things = things.wrong(value) if italian else []      # 'letto rumoros{M0.o}{F0.a}'
                    found = ([leftover.message(english)] if english else []) + ([things.message(on_things)] if on_things else [])
                    if found and not last_round:      # 'Chiedi sul Soulmate': si rifà dicendo che cosa non va
                        candidates[text] = (value, issues + found)
                        if english:
                            half[text] = english
                        if on_things:
                            tagged[text] = on_things
                        retry.append(text)
                        continue
                    issues = issues + found
                    result.translations[text] = value
                    candidates.pop(text, None)
                    if issues or note:
                        result.warnings[text] = issues + note
                progress()

            pending = retry
            if shrink:
                group_items = max(1, group_items // 2)

        give_up(pending, msg('not translated'))
        return self._finish(result, candidates)

    def _in_pieces(self, text: str, system: str) -> Optional[str]:
        """Ultima risorsa se il modello continua a rovinare i codici: gli si mandano solo le parole fra un codice e l'altro."""
        from engines import obey, spending

        def translate(words: List[str]) -> Optional[List[str]]:
            if spending.stop_reason(self):
                return None
            completion = self.complete(system, json.dumps({str(i + 1): w for i, w in enumerate(words)}, ensure_ascii=False))
            spending.charge(self, completion)
            answer = parse_json_object(completion.text) if completion.status_code == 200 else None
            values = [_check_value((answer or {}).get(str(i + 1)))[1] for i in range(len(words))]
            return None if None in values else [match_case(w, v) for w, v in zip(words, values)]

        return obey.translate_pieces(text, translate)

    @staticmethod
    def _finish(result: BatchResult, candidates: Dict[str, Tuple[str, List[str]]]) -> BatchResult:
        """Le stringhe con segnaposto alterati che non si sono riprese vengono tenute, segnate da rivedere."""
        for text, (value, issues) in candidates.items():
            if text not in result.translations and text in result.failed:
                result.translations[text] = value
                result.warnings[text] = issues
                del result.failed[text]
        return result

    def translate(self, text: str) -> Response:
        """Interfaccia comune dei motori: una sola stringa."""
        result = self.translate_texts([text])
        if text in result.translations:
            return Response(200, result.translations[text], tuple(result.warnings.get(text, ())))
        if result.error:
            return Response(result.status_code, result.error)
        if result.stopped:
            return Response(http.CODICE_ANNULLATO, result.stopped)
        return Response(422, msg('Translation failed: {}.', result.failed.get(text) or msg('unknown reason')))
