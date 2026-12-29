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
from singletons.messages import msg

STBL_TYPE = 0x220557DA


def verify_package(path: str, expected: Optional[Dict[tuple, int]] = None, dest_locale: str = '') -> List[str]:
    """Elenco dei problemi trovati (vuoto = tutto a posto).

    `expected`: {(gruppo, istanza): numero di stringhe} che il programma ha scritto nelle tabelle di testo
    della lingua di destinazione; se si passa, ognuna deve esserci con lo stesso numero di stringhe.
    """
    problems: List[str] = []

    if not os.path.isfile(path):
        return [msg('the file does not exist after saving')]
    if os.path.getsize(path) < 96:
        return [msg('the file is empty or too small to be a package')]
    with open(path, 'rb') as fp:
        if fp.read(4) != b'DBPF':
            return [msg('the file is not a valid Sims 4 package (the DBPF header is missing)')]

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
        return [msg('the package cannot be read again ({})', exc)]

    if not stbl_ids:
        return [msg('the package contains no text table (STBL)')]

    if dest_locale:
        language = languages.by_locale(dest_locale)
        if not dest_found:
            problems.append(msg('no text table is in the target language {} (code {}): the game would not use it',
                                dest_locale, language.code if language else '?'))

    for instance, n in seen_instances.items():
        if n > 1:
            problems.append(msg('the text table 0x{} appears {} times with different groups: the game might use the '
                                'wrong one', f'{instance:016X}', n))

    for key, count in (expected or {}).items():
        if key not in found:
            problems.append(msg('the text table 0x{} written by the program is missing', f'{key[1]:016X}'))
        elif found[key] != count:
            problems.append(msg('the table 0x{} has {} strings instead of {}', f'{key[1]:016X}', found[key], count))

    return problems
