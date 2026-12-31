# -*- coding: utf-8 -*-

"""Richieste HTTP prudenti: una alla volta, con pausa minima e nuovi tentativi con attesa crescente."""

import queue
import threading
import time
from typing import Callable, Optional, Tuple

import requests

from engines.base import Response
from singletons.messages import msg
from engines.network import make_session, ProxyConfigError

# Impostato da chi vuole interrompere le attese (es. pulsante "Stop" della traduzione batch)
cancel_event = threading.Event()

CODICE_ANNULLATO = 499


class Cancelled(Exception):
    """L'utente ha premuto Stop mentre si aspettava una risposta."""


def interruptible(work: Callable):
    """Esegue `work` in un altro thread e ne restituisce il risultato, ma smette di aspettare appena parte lo Stop.

    Una richiesta di rete già partita non si può troncare da fuori: la si lascia finire da sola, ignorandone l'esito.
    """
    box = queue.Queue(1)

    def run():
        try:
            box.put((work(), None))
        except BaseException as e:
            box.put((None, e))

    threading.Thread(target=run, daemon=True).start()
    while True:
        try:
            value, error = box.get(timeout=0.1)
        except queue.Empty:
            if cancel_event.is_set():
                raise Cancelled()
            continue
        if error is not None:
            raise error
        return value


def pause(seconds: float) -> bool:
    """Attende; restituisce False se l'attesa è stata interrotta da cancel_event."""
    if seconds <= 0:
        return not cancel_event.is_set()
    return not cancel_event.wait(seconds)


class Throttle:
    """Garantisce una pausa minima tra due richieste, anche se arrivano da thread diversi."""

    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self._lock = threading.Lock()
        self._last = 0.0

    def wait_turn(self) -> bool:
        with self._lock:
            delay = self._last + self.min_interval - time.monotonic()
            if not pause(delay):
                return False
            self._last = time.monotonic()
            return True


def parse_retry_after(value: Optional[str], maximum: float = 120.0) -> Optional[float]:
    """Legge l'intestazione Retry-After (solo secondi); None se assente o non valida."""
    if not value:
        return None
    try:
        return max(0.0, min(float(value.strip()), maximum))
    except ValueError:
        return None


def request_with_retry(method: str, url: str, headers: dict, throttle: Throttle, service: str,
                       params: Optional[dict] = None, json_body: Optional[dict] = None,
                       timeout: int = 10, max_attempts: int = 5,
                       first_delay: float = 5.0, max_delay: float = 60.0
                       ) -> Tuple[Optional[requests.Response], Optional[Response]]:
    """GET o POST con nuovi tentativi su 429, errori 5xx e problemi di rete.

    Restituisce (risposta, None) se arriva una risposta utilizzabile (qualunque codice non ritentabile),
    oppure (None, Response con il messaggio d'errore) se i tentativi sono finiti o l'utente ha interrotto.
    """
    try:
        session = make_session()
    except ProxyConfigError as e:
        return None, Response(400, str(e))

    delay = first_delay
    last_error = ''
    last_status = 500

    for attempt in range(1, max_attempts + 1):
        if not throttle.wait_turn():
            return None, Response(CODICE_ANNULLATO, msg('Translation stopped.'))

        wait = None
        try:
            if method == 'POST':
                req = interruptible(lambda: session.post(url, json=json_body, headers=headers, timeout=timeout))
            else:
                req = interruptible(lambda: session.get(url, params=params, headers=headers, timeout=timeout))
            if req.status_code == 429 or req.status_code >= 500:
                last_status = req.status_code
                last_error = msg('error {}', req.status_code)
                wait = parse_retry_after(req.headers.get('Retry-After'))
            else:
                return req, None
        except Cancelled:
            return None, Response(CODICE_ANNULLATO, msg('Translation stopped.'))
        except (requests.ConnectionError, requests.Timeout) as e:  # include gli errori di proxy
            last_status = 500
            last_error = msg('connection failed ({})', e.__class__.__name__)

        if attempt < max_attempts:
            if not pause(min(wait, max_delay) if wait is not None else delay):
                return None, Response(CODICE_ANNULLATO, msg('Translation stopped.'))
            delay = min(max_delay, delay * 2)

    if last_status == 429:
        text = msg('{} has temporarily blocked the requests (error 429) after {} attempts. '
                   'Wait a few minutes and try again, or choose another engine.', service, max_attempts)
    else:
        text = (msg('{}: translation failed after {} attempts ({}).', service, max_attempts, last_error) + ' '
                + msg('Choose another engine or try again later.'))
    return None, Response(last_status, text)


def get_with_retry(url: str, params: dict, headers: dict, throttle: Throttle, service: str,
                   timeout: int = 10, max_attempts: int = 5,
                   first_delay: float = 5.0, max_delay: float = 60.0
                   ) -> Tuple[Optional[requests.Response], Optional[Response]]:
    """GET con nuovi tentativi (vedi request_with_retry)."""
    return request_with_retry('GET', url, headers, throttle, service, params=params, timeout=timeout,
                              max_attempts=max_attempts, first_delay=first_delay, max_delay=max_delay)


def post_json_with_retry(url: str, json_body: dict, headers: dict, throttle: Throttle, service: str,
                         timeout: int = 120, max_attempts: int = 4,
                         first_delay: float = 5.0, max_delay: float = 60.0
                         ) -> Tuple[Optional[requests.Response], Optional[Response]]:
    """POST con corpo JSON e nuovi tentativi (vedi request_with_retry). Timeout lungo: le risposte IA sono lente."""
    return request_with_retry('POST', url, headers, throttle, service, json_body=json_body, timeout=timeout,
                              max_attempts=max_attempts, first_delay=first_delay, max_delay=max_delay)
