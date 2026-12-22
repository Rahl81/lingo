# -*- coding: utf-8 -*-

"""Verifica di un pacchetto appena scritto: lo riapre e controlla che sia ciò che il gioco si aspetta.

Non può sapere se il gioco lo caricherà (dipende anche da impostazioni e cartelle del gioco, vedi README), ma
trova i problemi che dipendono dal file: pacchetto illeggibile, lingua sbagliata, stringhe perse, risorse doppie.
"""

import os
from typing import Dict, List, Optional

from packer.dbpf import DbpfPackage
from packer.stbl import Stbl
from singletons.languages import languages

STBL_TYPE = 0x220557DA


def verify_package(path: str, expected: Optional[Dict[tuple, int]] = None, dest_locale: str = '') -> List[str]:
    """Elenco dei problemi trovati (vuoto = tutto a posto).

    `expected`: {(gruppo, istanza): numero di stringhe} che il programma ha scritto nelle tabelle di testo
    della lingua di destinazione; se si passa, ognuna deve esserci con lo stesso numero di stringhe.
    """
    problems: List[str] = []

    if not os.path.isfile(path):
        return ['il file non esiste dopo il salvataggio']
    if os.path.getsize(path) < 96:
        return ['il file è vuoto o troppo piccolo per essere un pacchetto']
    with open(path, 'rb') as fp:
        if fp.read(4) != b'DBPF':
            return ['il file non è un pacchetto Sims 4 valido (manca l\'intestazione DBPF)']

    try:
        with DbpfPackage.read(path) as package:
            stbl_ids = package.search_stbl()
            found: Dict[tuple, int] = {}
            seen_instances: Dict[int, int] = {}
            for rid in stbl_ids:
                seen_instances[rid.instance] = seen_instances.get(rid.instance, 0) + 1
                found[(rid.group, rid.instance)] = len(Stbl(rid=rid, value=package[rid].content).strings)
            dest_found = [rid for rid in stbl_ids if rid.language == dest_locale] if dest_locale else list(stbl_ids)
    except Exception as exc:
        return [f'il pacchetto non si riesce a rileggere ({exc})']

    if not stbl_ids:
        return ['il pacchetto non contiene nessuna tabella di testo (STBL)']

    if dest_locale:
        language = languages.by_locale(dest_locale)
        if not dest_found:
            problems.append(f'nessuna tabella di testo è nella lingua di destinazione {dest_locale} '
                            f'(codice {language.code if language else "?"}): il gioco non la userebbe')

    for instance, n in seen_instances.items():
        if n > 1:
            problems.append(f'la tabella di testo 0x{instance:016X} compare {n} volte con gruppi diversi: '
                            f'il gioco potrebbe usare quella sbagliata')

    for key, count in (expected or {}).items():
        if key not in found:
            problems.append(f'manca la tabella di testo 0x{key[1]:016X} che il programma aveva scritto')
        elif found[key] != count:
            problems.append(f'la tabella 0x{key[1]:016X} ha {found[key]} stringhe invece di {count}')

    return problems
