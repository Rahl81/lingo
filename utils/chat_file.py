# -*- coding: utf-8 -*-

"""Tradurre a mano con una chat (DeepSeek): il file da allegare, le regole da incollare e la lettura della risposta.

Il programma non parla con il sito: prepara un file sul computer e legge quello che l'utente ha scaricato.
La risposta la scrive un modello, quindi si legge con tolleranza: puo' avere testo attorno, tag non protetti o fermarsi a meta'.
"""

import html
import os
import re
from typing import Dict, Iterable, List, Optional, Tuple
from xml.sax.saxutils import escape

from engines import genders, memory, obey, polish
from engines.placeholders import check_placeholders
from engines.prompt import build_system_prompt
from utils.functions import text_to_stbl

CHAT_URL = 'https://chat.deepseek.com/'
FOLDER = 'chat'                       # accanto al programma: resta fuori dalla copia pubblica
PART_CHARS = 12000                    # con "dividi in parti": quanto testo per file

_TABLE_OR_STRING = re.compile(r'<Table\b[^>]*?\binstance\s*=\s*["\'](?P<table>[0-9a-fA-F]+)["\']'
                              r'|<String\b[^>]*?\bid\s*=\s*["\'](?:0x)?(?P<id>[0-9a-fA-F]+)["\'][^>]*>(?P<body>.*?)</String>', re.DOTALL)
_CDATA = re.compile(r'^\s*<!\[CDATA\[(.*?)\]\]>\s*$', re.DOTALL)

XML_RULES = '''The attached file is XML. Every <String> has a <Source> (the original text) and an empty <Dest>.
- Write the translation of <Source> inside <Dest> of the same <String>, for EVERY <String>, from the first to the last.
- Change nothing else: same structure, same order, same "id", "instance" and "group", same <Source>.
- Inside <Dest> escape the characters as in <Source> (&lt; &gt; &amp;) and keep every \\n as it is.
- Give me back the complete file, to download, with the same name. No summary, no comments, no omitted parts.
- If it is too long for one answer, stop at the end of a </String> and wait for me to write "continue".'''


def rules_text() -> str:
    """Le stesse regole, glossario compreso, che ricevono i motori IA; cambia solo la forma della risposta."""
    return build_system_prompt().split('\n\nOUTPUT FORMAT\n')[0] + '\n\nWHAT TO DO WITH THE FILE\n' + XML_RULES


def to_send(items: Iterable) -> list:
    """Le righe che servono davvero: una per ogni testo diverso, senza i codici interni e i testi gia' decisi dall'utente."""
    unique = {}
    for item in items:
        if (item.source or '').strip():
            unique.setdefault(item.source, item)
    certain = decided(unique)
    return [item for source, item in unique.items() if source not in certain]


def decided(sources: Iterable[str]) -> Dict[str, str]:
    """Testi che non hanno bisogno della chat: codici interni, soli segnaposto, regole e glossario dell'utente."""
    found = memory.from_scratch(list(sources))
    result = {source: found.hits.get(source, source) for source in sources if source not in found.to_translate}
    for source in found.to_translate:
        value = obey.without_engine(source)
        if value is not None:
            result[source] = value
    return result


def parts(items: list, split: bool = False) -> List[list]:
    if not split:
        return [items] if items else []
    groups, size = [[]], 0
    for item in items:
        if groups[-1] and size + len(item.source) > PART_CHARS:
            groups.append([])
            size = 0
        groups[-1].append(item)
        size += len(item.source)
    return groups if items else []


def xml_text(items: list) -> str:
    tables: Dict[tuple, list] = {}
    for item in items:
        tables.setdefault((item.resource.str_instance, item.resource.str_group), []).append(item)
    lines = ['<?xml version="1.0" encoding="utf-8"?>', '<STBLXMLResources>', '  <Content>']
    for (instance, group), rows in tables.items():
        lines.append(f'    <Table instance="{instance}" group="{group}">')
        for item in rows:
            lines += [f'      <String id="{item.id:08x}">', f'        <Source>{escape(item.source)}</Source>',
                      '        <Dest></Dest>', '      </String>']
        lines.append('    </Table>')
    return '\n'.join(lines + ['  </Content>', '</STBLXMLResources>', ''])


def write(items: list, name: str, split: bool = False, folder: Optional[str] = None) -> List[str]:
    """Scrive i file da allegare e ne restituisce i percorsi. Quelli preparati prima per lo stesso mod vengono sostituiti."""
    folder = os.path.abspath(folder or FOLDER)
    os.makedirs(folder, exist_ok=True)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(' .') or 'mod'
    groups = parts(items, split)
    paths = []
    for number, group in enumerate(groups, 1):
        path = os.path.join(folder, (f'{name} - {number}' if len(groups) > 1 else name) + '.xml')
        with open(path, 'w', encoding='utf-8', newline='\n') as fp:
            fp.write(xml_text(group))
        paths.append(path)
    return paths


# --- la risposta --------------------------------------------------------------------------------------------------------

def _field(body: str, name: str) -> Optional[str]:
    m = re.search(rf'<{name}\b[^>]*>(.*)</{name}>', body, re.DOTALL)
    if not m:
        return None
    cdata = _CDATA.match(m.group(1))
    return text_to_stbl(cdata.group(1) if cdata else html.unescape(m.group(1)))


def read(text: str) -> List[Tuple[Optional[int], int, Optional[str], str]]:
    """[(istanza, codice riga, originale, traduzione)] delle sole righe tradotte."""
    result, instance = [], None
    for m in _TABLE_OR_STRING.finditer(text or ''):
        if m.group('table'):
            instance = int(m.group('table'), 16)
            continue
        value = _field(m.group('body'), 'Dest')
        if value and value.strip():
            result.append((instance, int(m.group('id'), 16), _field(m.group('body'), 'Source'), value))
    return result


def _same(a: str, b: str) -> bool:
    plain = lambda s: re.sub(r'[\W_]+', '', html.unescape((s or '').replace('\\n', ' '))).lower()
    return plain(a) == plain(b)


def match(rows: list, items: Iterable) -> Tuple[Dict[str, str], int]:
    """({originale: traduzione}, righe che non sono di questo mod). Il testo restituito deve essere quello della riga."""
    by_key, by_id = {}, {}
    for item in items:
        by_key[(item.resource.instance, item.id)] = item
        by_id.setdefault(item.id, []).append(item)
    found, strangers = {}, 0
    for instance, sid, source, value in rows:
        candidates = [by_key[(instance, sid)]] if (instance, sid) in by_key else by_id.get(sid, [])
        item = next((i for i in candidates if source is None or _same(source, i.source)), None)
        if item is None or (source is None and len({i.source for i in candidates}) > 1):
            strangers += 1
            continue
        edge = item.source[:len(item.source) - len(item.source.lstrip())]
        found[item.source] = edge + value.strip() + item.source[len(item.source.rstrip()):]
    return found, strangers


def check(source: str, value: str) -> Tuple[str, List[str]]:
    """Le stesse correzioni e gli stessi controlli dei motori: (testo, problemi)."""
    value = polish(source, value)
    return value, check_placeholders(source, value) + obey.problems(source, value) + genders.problems(value, source=source)
