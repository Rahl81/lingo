# -*- coding: utf-8 -*-

import html
import re
from collections import Counter
from singletons.messages import msg


# Codici "puri": devono tornare identici. {0.SimFirstName}, {M0.o}, ma anche {0}, {}, {SimFirstName}, {0?}
_CODE = (r'\{[A-Za-z]?\d+\.[^{}]+\}'
         r'|\{\d*\??\}'
         r'|\{\d*[A-Za-z_][A-Za-z0-9_]*\}'
         r'|\{[a-z]+_[a-z_]+\.[a-z_]+\}')
# Forme di genere senza numero o scritte al contrario ({M.his}{F.her}, {0M.he}): come {M0.he} non vanno al traduttore
# automatico, ma non si confrontano con l'originale (dentro ci sono parole)
_GENDER_VARIANT = r'\{(?:\d*[MF]|[MF][oO])\.[^{}]*\}'
# Codici con parole da tradurre ({S.Potato}{P.Potatoes}, {T.want}, {DAE0.x}): il testo cambia, il codice deve restare
_WORD_CODE_RE = re.compile(r'\{(S|P|T|DAE\d+)\.')


def extract_placeholders(text):
    """Sostituisce segnaposto del gioco e tag HTML con (0), (1)... prima di inviare il testo al motore."""
    extracted_items = []

    def save_and_replace_pattern(match):
        extracted_items.append(match.group(0))
        return f"({len(extracted_items) - 1})"

    modified_text = re.sub(_CODE + '|' + _GENDER_VARIANT + r'|<[^>]+>', save_and_replace_pattern, text)
    return modified_text, extracted_items


def insert_placeholders(text, placeholders):
    """Rimette al loro posto i segnaposto originali nel testo tradotto."""
    for i, placeholder in enumerate(placeholders):
        text = text.replace(f"({i})", placeholder)

    text = re.sub(r'(<[^/][^>]+>)\s+', r'\1', text)
    text = re.sub(r'\s+(</[^>]+>)', r'\1', text)

    return text


# Elementi che devono tornare identici dopo la traduzione (vedi regole_it.yaml, "da_preservare")
_TOKEN_RE = re.compile(_CODE + r'|</?[a-zA-Z][^>]*>|&[a-zA-Z]+;|&#\d+;')
_MARKER_RE = re.compile(r'\(\d+\)')
# Tag di genere ({M0.o}{F0.a}): il traduttore può aggiungerne (l'italiano ne ha bisogno), l'originale no
_GENDER_RE = re.compile(r'\{[MF]\d+\.[^{}]*\}')


def _count_newlines(text: str) -> int:
    return text.replace('\r\n', '\n').count('\n') + text.count('\\n')


def check_placeholders(original: str, translated: str) -> list:
    """Confronta originale e traduzione. Restituisce l'elenco dei problemi (vuoto = tutto a posto).

    Controlla segnaposto del gioco ({0.SimFirstName}, {M0.o}...), tag HTML, entità HTML e numero di a capo.
    L'ordine può cambiare (l'italiano riordina le parole); contano presenza e numero.
    """
    problems = []

    # I tag di genere ({M0.he}{F0.she} -> {M0.lui}{F0.lei}) contengono parole da tradurre: non si confrontano
    # con l'originale. Che siano in coppia M/F lo verifica rules.py.
    orig = Counter(t for t in _TOKEN_RE.findall(original) if not _GENDER_RE.fullmatch(t))
    tran = Counter(t for t in _TOKEN_RE.findall(translated) if not _GENDER_RE.fullmatch(t))

    for token, n in (orig - tran).items():
        problems.append(msg('missing {}', token) + (f' (x{n})' if n > 1 else ''))
    for token, n in (tran - orig).items():
        problems.append(msg('{} added or changed', token) + (f' (x{n})' if n > 1 else ''))

    lost = Counter(_WORD_CODE_RE.findall(original))
    found = Counter(_WORD_CODE_RE.findall(translated))
    for code in sorted(set(lost) | set(found)):
        if lost[code] != found[code]:
            problems.append(msg('different number of {} codes (original {}, translation {})', '{' + code + '.…}', lost[code], found[code]))

    # Resti dei segnaposto temporanei (0), (1)... che il motore ha inventato o spostato male
    resti = Counter(_MARKER_RE.findall(translated)) - Counter(_MARKER_RE.findall(original))
    for marker in resti:
        problems.append(msg('leftover temporary placeholder {}', marker))

    n_orig, n_tran = _count_newlines(original), _count_newlines(translated)
    if n_orig != n_tran:
        problems.append(msg('different number of line breaks (original {}, translation {})', n_orig, n_tran))

    return problems


# Entità che i motori tendono a "decodificare" (&amp; -> &): si rimettono se l'originale le aveva
_ENTITY_CHARS = (('&amp;', '&', re.compile(r'&(?![a-zA-Z]+;|#\d+;)')),
                 ('&lt;', '<', re.compile(r'<(?![/a-zA-Z!])')),
                 ('&gt;', '>', re.compile(r'>')))
_REAL_TAG = re.compile(r'(</?[a-zA-Z][^<>]*>)')


def repair_entities(original: str, translated: str) -> str:
    """Rimette &amp; &lt; &gt; quando il motore li ha trasformati nel carattere semplice (& < >).

    Si sostituisce solo dove l'originale ne aveva più della traduzione, e solo fuori dai tag veri (<b>...).
    """
    for entity, _char, raw in _ENTITY_CHARS:
        need = original.count(entity) - translated.count(entity)
        if need <= 0:
            continue
        pieces = _REAL_TAG.split(translated)
        for i in range(0, len(pieces), 2):          # i pezzi dispari sono tag veri: non si toccano
            if need <= 0:
                break
            pieces[i], done = raw.subn(entity, pieces[i], count=need)
            need -= done
        translated = ''.join(pieces)
    return translated


_ENTITY = re.compile(r'&(?:[a-zA-Z]+|#\d+|#x[0-9a-fA-F]+);')
_ANY_TAG = re.compile(r'</?[a-zA-Z][^<>]*>')
_HTML_TAG = re.compile(r'</?(?:i|b|u|s|em|strong|span|font|p|div|br|a|g|x|bx|ex|ph|bpt|ept|it|sub|sup|small|big)(?:\s[^<>]*)?/?>', re.IGNORECASE)
_WRAPS = (('(', ')'), ('[', ']'), ('"', '"'), ('“', '”'), ('«', '»'))


def remove_invented_codes(original: str, translated: str) -> str:
    """Toglie entità (&lt; &#10;) e tag HTML che l'originale non ha: arrivano dagli archivi dei traduttori automatici.

    Se l'originale ne contiene, non si tocca niente: lì decide il confronto dei segnaposto.
    """
    if not original or not translated:
        return translated
    result = translated
    if not _ENTITY.search(original) and _ENTITY.search(result):
        result = html.unescape(result).replace('\xa0', ' ').strip()
    if not _ANY_TAG.search(original) and '&lt;' not in original and _HTML_TAG.search(result):
        result = re.sub(r'\s*<br\s*/?>\s*', ' ', result, flags=re.IGNORECASE)
        result = _HTML_TAG.sub('', result).strip()
    return result if result.strip() else translated


def remove_invented_wrapping(original: str, translated: str) -> str:
    """Toglie parentesi o virgolette messe attorno a tutta la frase, se l'originale non ne ha nessuna."""
    text = (translated or '').strip()
    for start, end in _WRAPS:
        inside = text[1:-1]
        if len(text) > 2 and text[0] == start and text[-1] == end and start not in inside and end not in inside \
                and not any(c in (original or '') for c in '()[]"“”«»') and inside.strip():
            return inside.strip()
    return translated


def _keep_lost_word(original: str, right: str, wrong: str) -> str:
    """Se il modello ha scritto '{0.Nemici}' al posto di '{0.String} Enemies', rimettendo solo '{0.String}' la parola
    'Nemici' andrebbe persa: si rimette accanto al segnaposto (dopo, o prima se nell'originale la parola lo precedeva).

    Solo per {N.String} e se nell'originale il segnaposto ha accanto una parola vera (con lettere) e il nome scritto dal modello
    non è un nome di segnaposto già noto; altrimenti ('{0.String}' -> '{0.Impostazioni}' senza parole vicine) si ripristina e basta.
    """
    name = wrong[wrong.index('.') + 1:-1].strip() if '.' in wrong else ''
    own = right[right.index('.') + 1:-1].strip().lower() if '.' in right else ''
    # Solo per i segnaposto generici {N.String}: negli altri ({0.Number} -> {0.Numero}) il modello ha tradotto il NOME
    # del segnaposto, non una parola vicina, e aggiungerla darebbe 'Numero Amici'.
    if own != 'string' or not name or not name.replace('_', '').isalpha() or name.lower().startswith(('string', 'testo')):
        return right
    after = re.search(re.escape(right) + r'[ ]([^\W\d_]{2,})(?![^\W\d_{])', original)
    before = re.search(r'(?<![^\W\d_{])([^\W\d_]{2,})[ ]' + re.escape(right), original)
    if after:
        word = name if after.group(1)[:1].isupper() else name[:1].lower() + name[1:]
        return f'{right} {word}'
    if before:
        word = name if before.group(1)[:1].isupper() else name[:1].lower() + name[1:]
        return f'{word} {right}'
    return right


def repair_placeholders(original: str, translated: str) -> str:
    """Rimette l'originale quando un modello ha *modificato* un segnaposto (es. {0.String} -> {0.Impostazioni}).

    Si interviene solo se i segnaposto mancanti e quelli in più sono lo stesso numero (uno cambiato per uno):
    il primo in più prende il posto del primo mancante, e così via. Negli altri casi il testo resta com'è,
    perché non si può sapere cosa è successo (il controllo check_placeholders lo segnalerà).
    """
    translated = repair_entities(original, translated)
    orig = Counter(t for t in _TOKEN_RE.findall(original) if not _GENDER_RE.fullmatch(t))
    tran = Counter(t for t in _TOKEN_RE.findall(translated) if not _GENDER_RE.fullmatch(t))
    missing = []
    for token in (t for t in _TOKEN_RE.findall(original) if not _GENDER_RE.fullmatch(t)):
        if (orig - tran).get(token, 0) > missing.count(token):
            missing.append(token)
    extra = tran - orig
    if not missing or sum(extra.values()) != len(missing):
        return translated

    replacements = iter(missing)
    pending = Counter(extra)

    def swap(match):
        token = match.group(0)
        if pending.get(token, 0) > 0:
            pending[token] -= 1
            right = next(replacements)
            return _keep_lost_word(original, right, token)
        return token

    return _TOKEN_RE.sub(lambda m: m.group(0) if _GENDER_RE.fullmatch(m.group(0)) else swap(m), translated)
