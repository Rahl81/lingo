# -*- coding: utf-8 -*-
"""La chat di Lingo: domande libere, risposte brevi, SOLO con Ollama in locale (gratis, nulla esce dal computer).
Al modello non si manda niente di personale: solo la domanda scritta e una descrizione del programma."""

import re
from typing import List, Optional, Tuple

import requests

from engines import ollama_tools

MAX_ANSWER_CHARS = 420
HISTORY_TURNS = 3                # quante domande/risposte precedenti si ricordano

# Le azioni che Lingo puo' proporre con un pulsante, e le parole della DOMANDA che le fanno proporre. Il modello non
# sceglie nulla: decide il programma, cosi' un modello piccolo non puo' inventare azioni a sproposito.
# (l'ordine conta: le piu' specifiche prima, 'apri' per ultima perche' compare in "apri la scansione")
ACTIONS = {
    'scan_mods': ('scansion', 'scansiona', 'scansire', 'scan ', 'cartella dei mod', 'quali mod'),
    'glossary': ('glossario', 'glossary'),
    'check_translations': ('controlla', 'controllare', 'verifica', 'check'),
    'options': ('opzioni', 'impostazioni', 'options', 'settings', 'ollama', 'tema', 'lingua'),
    'guide': ('guida', 'aiuto', 'help', 'guide', 'manuale'),
    'translate': ('traduzione automatica', 'traduci', 'tradurre', 'translate', 'traduzione'),
    'load_file': ('apri', 'aprire', 'carica', 'caricare', 'open ', 'load '),
}
THINK_TAG = re.compile(r'<think>.*?</think>', re.DOTALL | re.IGNORECASE)

# Errori che la finestra trasforma in frasi (tradotte) per l'utente
NO_OLLAMA, NO_MODEL, FAILED = 'no_ollama', 'no_model', 'failed'


def system_prompt(language_name: str = 'Italian', file_open: bool = False, button_names: Optional[List[str]] = None) -> str:
    return (
        f"You are Lingo, a small, friendly robot helper inside \"Lingo - Sims 4 Translator\" (you are its mascot), a program that translates "
        f"The Sims 4 mods (.package files) into the user's language.\n"
        f"Reply in {language_name}, in at most 3 short sentences, in plain text (no markdown, no lists).\n"
        f"What the program does: opens mod files and shows every string with its original and its translation; "
        f"translates from dictionaries made of earlier translations (free), from Google or MyMemory, or with AI "
        f"(Ollama runs on this computer for free); keeps a glossary; checks gender tags like {{M0.o}}{{F0.a}} and "
        f"placeholders; scans the whole Mods folder; saves the translated .package next to the original. "
        f"The Options window has the tab 'AI engines' where Ollama can be installed and its models downloaded.\n"
        f"{'A file is open right now.' if file_open else 'No file is open right now.'}\n"
        f"The program has a sidebar and menus with buttons; when you mention one, use exactly these names: "
        f"{', '.join(button_names) if button_names else 'Load file, Scan mods, Automatic translation, Check translations, Glossary, Options, Guide'}. "
        f"Never write code names or tags.\n"
        f"You cannot start anything yourself: never say that something is running, started or done.\n"
        f"If you do not know something about the program, say so and suggest the guide (Help > Guide) instead of "
        f"guessing. Never ask for personal data. Stay on the topic of the program and of translating mods."
    )


def suggest_action(question: str) -> Optional[str]:
    """L'azione da proporre con un pulsante, se la domanda ne nomina chiaramente una (altrimenti None)."""
    low = ' ' + (question or '').lower() + ' '
    for action, words in ACTIONS.items():
        if any(w in low for w in words):
            return action
    return None


def parse_reply(text: str) -> str:
    """Toglie i pensieri del modello, ogni etichetta e il markdown; accorcia se troppo lunga."""
    text = THINK_TAG.sub('', text or '').strip()
    text = re.sub(r'\[\[[^\]]*\]\]', '', text)
    text = re.sub(r'[*_`#]+', '', text)                      # niente simboli di markdown nel fumetto
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) > MAX_ANSWER_CHARS:
        cut = text[:MAX_ANSWER_CHARS]
        end = max(cut.rfind('. '), cut.rfind('! '), cut.rfind('? '))
        text = cut[:end + 1] if end > 120 else cut.rstrip() + '...'
    return text


def pick_model(installed: Optional[List[str]], configured: str = '') -> Optional[str]:
    """Il modello da usare: quello scelto nelle Opzioni se c'e', altrimenti il migliore tra quelli installati."""
    if not installed:
        return None
    if configured and ollama_tools.is_installed(configured, installed):
        return configured
    order = [m.tag for m in reversed(ollama_tools.RECOMMENDED)]          # dal piu' capace al piu' leggero
    for tag in order:
        if ollama_tools.is_installed(tag, installed):
            return tag
    return installed[0]


def warm_up(model: str, base_url: str = ollama_tools.BASE_URL, timeout: float = 120.0) -> bool:
    """Fa caricare il modello in memoria (la prima domanda sarebbe lenta) e lo tiene pronto per 10 minuti."""
    try:
        r = ollama_tools._session().post(base_url + '/api/generate', json={'model': model, 'keep_alive': '10m'},
                                         timeout=timeout)
        return r.status_code == 200
    except requests.RequestException:
        return False


def ask(question: str, history: List[Tuple[str, str]], model: str, language_name: str = 'Italian',
        file_open: bool = False, button_names: Optional[List[str]] = None, base_url: str = ollama_tools.BASE_URL, timeout: float = 120.0) -> Tuple[str, Optional[str]]:
    """Fa la domanda a Ollama. Restituisce (risposta, azione). Alza RuntimeError(NO_OLLAMA / FAILED)."""
    messages = [{'role': 'system', 'content': system_prompt(language_name, file_open, button_names)}]
    for q, a in history[-HISTORY_TURNS:]:
        messages += [{'role': 'user', 'content': q}, {'role': 'assistant', 'content': a}]
    messages.append({'role': 'user', 'content': question})
    body = {'model': model, 'messages': messages, 'stream': False, 'think': False,
            'options': {'temperature': 0.4, 'num_predict': 260}}
    try:
        r = ollama_tools._session().post(base_url + '/api/chat', json=body, timeout=timeout)
        r.raise_for_status()
        content = r.json().get('message', {}).get('content', '')
    except requests.ConnectionError as e:
        raise RuntimeError(NO_OLLAMA) from e
    except (requests.RequestException, ValueError) as e:
        raise RuntimeError(FAILED) from e
    text = parse_reply(content)
    if not text:
        raise RuntimeError(FAILED)
    return text, suggest_action(question)
