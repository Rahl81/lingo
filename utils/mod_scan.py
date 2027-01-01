# -*- coding: utf-8 -*-

"""Scansione della cartella dei mod: dice, file per file, quanto è tradotto. Legge soltanto, non modifica nulla.

Stati (per la lingua di destinazione scelta nel programma):
  NO_TEXT         il file non ha testi (la maggior parte dei CC): non si elenca
  NOT_TRANSLATED  nessuna stringa tradotta
  OUTDATED        c'è una traduzione ma il mod ha stringhe nuove (o la traduzione ne ha di non più esistenti)
  INCOMPLETE      stringhe ancora uguali all'originale (con lettere: nomi, numeri e sigle non contano)
  COMPLETE        tutto tradotto
  MARKED          segnato a mano come già tradotto: resta fuori finché il file non cambia (data, dimensione)
  TRANSLATION_FILE  file di traduzione fatto dal programma (nome con la lingua di destinazione, es. _ITA_IT):
                  non si legge e non si analizza
Il "già tradotto" è una stima: una frase che in italiano si scrive uguale all'inglese risulta non tradotta.
"""

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, asdict
from typing import Callable, Dict, Iterable, List, Optional

from packer.dbpf import DbpfPackage
from packer.stbl import Stbl
from singletons.messages import msg

NO_TEXT = 'no_text'
NOT_TRANSLATED = 'not_translated'
OUTDATED = 'outdated'
INCOMPLETE = 'incomplete'
COMPLETE = 'complete'
TRANSLATION_FILE = 'translation_file'
MARKED = 'marked'      # l'utente ha segnato il file come "già tradotto"
ERROR = 'error'

# Segnaposto e simili: tolti prima di cercare le lettere
_NOISE = re.compile(r'\{[^{}]*\}|</?[a-zA-Z][^>]*>|&[a-zA-Z]+;|&#\d+;|\\n')
_LETTER = re.compile(r'[^\W\d_]')

CACHE_VERSION = 3

ONLY_CODES = 'contiene solo codici interni'
IGNORED = 'ignorato'             # nota di un file MARKED che l'utente non vuole piu' vedere, nemmeno se cambia


@dataclass
class ScanResult:
    path: str
    status: str
    total: int = 0          # stringhe dell'originale
    translated: int = 0     # già tradotte nella lingua di destinazione
    untranslated: int = 0   # presenti ma ancora uguali all'originale
    missing: int = 0        # nell'originale ma non nella destinazione (mod aggiornato)
    obsolete: int = 0       # nella destinazione ma non più nell'originale
    source_used: str = ''   # lingua usata come originale
    note: str = ''
    companions: tuple = ()  # file di traduzione a parte usati per il conteggio

    @property
    def to_do(self) -> int:
        return self.untranslated + self.missing

    @property
    def percent(self) -> int:
        return round(100 * self.translated / self.total) if self.total else 0


# Nomi che l'autore usa dentro il mod: una sola "parola" con trattini bassi, un nome di file, variabileScrittaCosi, un sito
_CODE = re.compile(r'(?=\S*[A-Za-z0-9]_[A-Za-z0-9])[!-;=?-\[\]-z|~]+'
                   r'|[^\s{}<>]+\.(?:package|ts4script)'
                   r'|[a-z][a-z0-9]*(?:[A-Z][A-Za-z0-9]*)+(?:-[A-Za-z0-9]+)?'
                   r'|(?:https?://|www\.)[^\s{}<>]+')


def is_code(text: str) -> bool:
    """Un codice interno del mod (posturalpost_moduletwo_sub), non una frase: di norma resta com'e'."""
    return bool(_CODE.fullmatch((text or '').strip()))


_ANIMATOR = re.compile(r'(?:\d+_)?WW_([^_\s.]+)', re.IGNORECASE)


def stays(text: str, path: str) -> bool:
    """In questo mod il testo resta com'e': un codice interno, o il nome dell'autore di animazioni (Quin in WW_Quin_...)."""
    if is_code(text):
        return True
    author = _ANIMATOR.match(os.path.basename(path))
    return bool(author) and (text or '').strip().lower() == author.group(1).lower()


def has_letters(text: str) -> bool:
    """Il testo è davvero traducibile? No se, tolti segnaposto e tag, non ha lettere o è una sola parola in maiuscolo
    (nomi e sigle come SHUSHU, OK, DJ: si scrivono uguali in tutte le lingue) o è un codice interno del mod."""
    if is_code(text):
        return False
    clean = _NOISE.sub('', text or '').strip()
    if not _LETTER.search(clean):
        return False
    return not (len(clean.split()) == 1 and clean.isupper())


# indice delle traduzioni già fatte: {istanza base: {id stringa: testo}}, preso da tutti i file _ITA_IT della cartella
TranslationIndex = Dict[int, Dict[int, str]]


def build_translation_index(files: Iterable[str], dest: str, cancelled: Optional[Callable[[], bool]] = None) -> TranslationIndex:
    """Legge i file di traduzione e raccoglie le righe tradotte, qualunque sia il nome del file o la cartella.

    Il programma salva le traduzioni con gli stessi identificativi (gruppo/istanza/id) dell'originale: così una
    riga si riconosce dal contenuto e non dal nome del file (anche i file "uniti" di più moduli funzionano).
    """
    index: TranslationIndex = {}
    for path in files:
        if cancelled and cancelled():
            break
        try:
            tables = read_tables(path, dest).get(dest, {})
        except Exception:
            continue
        for base, strings in tables.items():
            index.setdefault(base, {}).update({sid: t for sid, t in strings.items() if t})
    return index


def index_stamp(files: Iterable[str]) -> str:
    """Impronta dei file di traduzione: cambia se ne cambia uno (data/dimensione) o se ne aggiunge/toglie uno."""
    parts = []
    for f in sorted(files):
        try:
            st = os.stat(f)
            parts.append(f'{f}|{int(st.st_mtime)}|{st.st_size}')
        except OSError:
            pass
    return hashlib.sha1('\n'.join(parts).encode('utf-8')).hexdigest()[:16] if parts else ''


def scan_package(path: str, source: str, dest: str, companions: Iterable[str] = (),
                 index: Optional[TranslationIndex] = None) -> ScanResult:
    """Analizza un pacchetto. Non solleva errori: un file illeggibile dà lo stato ERROR.

    `companions`: file di traduzione a parte (1_Mod_ITA_IT.package): le loro righe nella lingua di destinazione
    si sommano a quelle del file stesso, così una traduzione fatta "a parte" conta come fatta.
    """
    if source == dest:
        source = 'ENG_US'       # lingua di partenza = destinazione (si traduce dal testo già nel mod): per contare si confronta con l'inglese
    try:
        return _scan(path, source, dest, list(companions), index)
    except Exception as exc:
        return ScanResult(path, ERROR, note=str(exc) or exc.__class__.__name__)


def read_tables(path: str, only: str = '') -> Dict[str, Dict[int, Dict[int, str]]]:
    tables: Dict[str, Dict[int, Dict[int, str]]] = {}     # lingua -> {istanza base -> {id: testo}}
    with DbpfPackage.read(path) as package:
        for rid in package.search_stbl():
            language = rid.language
            if not language or (only and language != only):
                continue
            tables.setdefault(language, {})[rid.base_instance] = Stbl(rid=rid, value=package[rid].content).strings
    return tables


def _scan(path: str, source: str, dest: str, companions: List[str], index: Optional[TranslationIndex] = None) -> ScanResult:
    tables = read_tables(path)
    used: List[str] = []
    from_index = 0
    for extra in companions:
        try:
            extra_tables = read_tables(extra, dest).get(dest, {})
        except Exception:
            continue            # un file di traduzione illeggibile non blocca l'analisi dell'originale
        if extra_tables:
            used.append(os.path.basename(extra))
            merged = tables.setdefault(dest, {})
            for base, strings in extra_tables.items():
                merged.setdefault(base, {}).update(strings)

    tables = {lang: {b: s for b, s in t.items() if s} for lang, t in tables.items()}
    tables = {lang: t for lang, t in tables.items() if t}
    if not tables:
        return ScanResult(path, NO_TEXT)

    source_used = source
    note = ''
    if source not in tables:
        others = [lang for lang in tables if lang != dest]
        if not others:
            # c'è solo la lingua di destinazione: non si può confrontare con un originale
            total = sum(len(s) for s in tables[dest].values())
            return ScanResult(path, COMPLETE, total, total, source_used=dest,
                              note='contiene solo la lingua di destinazione')
        source_used = others[0]
        note = f'originale non presente: usata la lingua {source_used}'

    src_tables = tables[source_used]
    dst_tables = tables.get(dest, {})

    if index and source_used != dest:
        # righe tradotte in altri file di traduzione (anche in un'altra cartella): valgono se nel file sono mancanti o uguali all'originale
        dst_tables = {b: dict(s) for b, s in dst_tables.items()}
        for base, strings in src_tables.items():
            known = index.get(base)
            if not known:
                continue
            dst = dst_tables.setdefault(base, {})
            for sid, text in strings.items():
                new = known.get(sid)
                if new and (sid not in dst or dst[sid] == text) and new != text:
                    dst[sid] = new
                    from_index += 1

    total = translated = untranslated = missing = codes = 0
    for base, strings in src_tables.items():
        dst = dst_tables.get(base, {})
        for sid, text in strings.items():
            if dst.get(sid, text) == text and stays(text, path):
                codes += 1                   # non c'e' niente da tradurre; se l'utente l'ha tradotto conta come le altre
                continue
            total += 1
            if sid not in dst:
                missing += 1
            elif dst[sid] == text and has_letters(text):
                untranslated += 1
            else:
                translated += 1
    if codes and not total:
        return ScanResult(path, COMPLETE, codes, codes, source_used=source_used, note=ONLY_CODES, companions=tuple(used))
    obsolete = sum(1 for base, dst in dst_tables.items() for sid in dst if sid not in src_tables.get(base, {}))

    if translated == 0:
        status = NOT_TRANSLATED
    elif missing or obsolete:
        status = OUTDATED
    elif untranslated:
        status = INCOMPLETE
    else:
        status = COMPLETE
    if used:
        note = (note + ' ' if note else '') + 'traduzione anche in: ' + ', '.join(used)
    if from_index:
        note = (note + ' ' if note else '') + f'{from_index} righe tradotte in altri file di traduzione'
    return ScanResult(path, status, total, translated, untranslated, missing, obsolete, source_used, note, tuple(used))


def split_patterns(text: str) -> List[str]:
    """'_ITA_IT, _translate_' -> ['_ita_it', '_translate_'] (minuscolo, senza vuoti)."""
    return [p.strip().lower() for p in re.split(r'[,;\n]', text or '') if p.strip()]


def is_translation_file(path: str, dest: str, patterns: Iterable[str] = ()) -> bool:
    """Il nome del file contiene la lingua di destinazione (_ITA_IT) o uno dei modelli indicati dall'utente."""
    name = os.path.splitext(os.path.basename(path))[0].lower()
    return bool(dest and ('_' + dest.lower()) in name) or any(p in name for p in patterns)


_PREFIX = re.compile(r'^(?:\d+_|z_)')


def translation_key(path: str, dest: str, patterns: Iterable[str] = ()) -> str:
    """Nome "di base" di un file senza i pezzi che aggiunge il programma: '1_Mod_ITA_IT.package' -> 'mod'."""
    name = os.path.splitext(os.path.basename(path))[0].lower()
    if dest:
        name = name.replace('_' + dest.lower(), '')
    for p in patterns:
        name = name.replace(p, '')
    return _PREFIX.sub('', name).strip(' _-')


def find_companions(path: str, dest: str, patterns: Iterable[str] = ()) -> List[str]:
    """File di traduzione a parte, nella stessa cartella, che appartengono a questo mod (es. 1_Mod_ITA_IT.package)."""
    folder = os.path.dirname(path)
    key = translation_key(path, dest, patterns)
    if not key or is_translation_file(path, dest, patterns):
        return []
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    return sorted(os.path.join(folder, n) for n in names if n.lower().endswith('.package')
                  and is_translation_file(n, dest, patterns) and translation_key(n, dest, patterns) == key)


def find_packages(folder: str, subfolders: bool = True, cancelled: Optional[Callable[[], bool]] = None) -> List[str]:
    found: List[str] = []
    if not folder or not os.path.isdir(folder):
        return found
    if subfolders:
        for root, _dirs, files in os.walk(folder):
            if cancelled and cancelled():
                break
            found.extend(os.path.join(root, f) for f in files if f.lower().endswith('.package'))
    else:
        found = [os.path.join(folder, f) for f in os.listdir(folder)
                 if f.lower().endswith('.package') and os.path.isfile(os.path.join(folder, f))]
    return sorted(found, key=str.lower)


class ScanMarks:
    """File che l'utente ha segnato come "già tradotti".

    Per ogni file si ricorda data di modifica e dimensione del momento in cui è stato segnato: se il file cambia
    (per esempio il mod si aggiorna) la segnalazione decade da sola e il file torna nelle scansioni.
    Sta in un file a parte dalla cache dei risultati: la cache si può cancellare, le segnalazioni no.
    """

    def __init__(self, path: Optional[str] = None) -> None:
        self.path = path
        self.__data: Dict[str, dict] = {}
        if path and os.path.isfile(path):
            try:
                with open(path, encoding='utf-8') as fp:
                    raw = json.load(fp)
                self.__data = raw.get('files', {}) if isinstance(raw, dict) else {}
            except (OSError, ValueError):
                self.__data = {}

    @staticmethod
    def _stamp(path: str) -> list:
        st = os.stat(path)
        return [int(st.st_mtime), st.st_size]

    def mark(self, path: str, ignored: bool = False) -> None:
        """`ignored`: il mod non interessa proprio, quindi la segnalazione resta anche quando il file cambia."""
        try:
            self.__data[path] = {'stamp': self._stamp(path), 'when': int(time.time())}
            if ignored:
                self.__data[path]['ignored'] = True
        except OSError:
            return
        self.save()

    def unmark(self, path: str) -> None:
        if self.__data.pop(path, None) is not None:
            self.save()

    def is_marked(self, path: str) -> bool:
        entry = self.__data.get(path)
        if not entry:
            return False
        if entry.get('ignored'):
            return True
        try:
            return entry.get('stamp') == self._stamp(path)
        except OSError:
            return False

    def is_ignored(self, path: str) -> bool:
        return bool(self.__data.get(path, {}).get('ignored'))

    def count(self) -> int:
        return len(self.__data)

    def save(self) -> None:
        if not self.path:
            return
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            with open(self.path, 'w', encoding='utf-8') as fp:
                json.dump({'version': 1, 'files': self.__data}, fp, ensure_ascii=False)
        except OSError:
            pass


class ScanCache:
    """Ricorda i risultati: un file non cambiato (stessa data e dimensione, stesse lingue) non si rilegge."""

    def __init__(self, path: Optional[str] = None) -> None:
        self.path = path
        self.__data: Dict[str, dict] = {}
        if path and os.path.isfile(path):
            try:
                with open(path, encoding='utf-8') as fp:
                    raw = json.load(fp)
                if raw.get('version') == CACHE_VERSION:
                    self.__data = raw.get('files', {})
            except (OSError, ValueError):
                self.__data = {}

    @staticmethod
    def signature(path: str, source: str, dest: str, companions: Iterable[str] = ()) -> list:
        st = os.stat(path)
        extra = [[c, int(os.stat(c).st_mtime), os.stat(c).st_size] for c in companions]   # se cambiano, si rilegge
        return [int(st.st_mtime), st.st_size, source, dest, extra]

    def get(self, path: str, source: str, dest: str, companions: Iterable[str] = (), idx: str = '') -> Optional[ScanResult]:
        entry = self.__data.get(path)
        try:
            if entry and entry['sig'] == self.signature(path, source, dest, companions) \
                    and (not entry.get('dep') or entry.get('idx') == idx):
                data = dict(entry['result'])
                data['companions'] = tuple(data.get('companions', ()))
                return ScanResult(**data)
        except (OSError, TypeError, KeyError):
            pass
        return None

    def put(self, result: ScanResult, source: str, dest: str, companions: Iterable[str] = (), idx: str = '') -> None:
        try:
            # dipendono dai file di traduzione i file ancora "da fare" e quelli che devono la loro traduzione a quei file
            depends = result.status in (NOT_TRANSLATED, OUTDATED, INCOMPLETE) or 'altri file di traduzione' in result.note
            self.__data[result.path] = {'sig': self.signature(result.path, source, dest, companions),
                                        'dep': depends, 'idx': idx, 'result': asdict(result)}
        except OSError:
            pass

    def depends(self, path: str) -> None:
        """Il risultato vale solo finché l'impronta `idx` resta quella (per gli script: i package vicini)."""
        if path in self.__data:
            self.__data[path]['dep'] = True

    def save(self) -> None:
        if not self.path:
            return
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            with open(self.path, 'w', encoding='utf-8') as fp:
                json.dump({'version': CACHE_VERSION, 'files': self.__data}, fp, ensure_ascii=False)
        except OSError:
            pass


def scan_folder(folder: str, source: str, dest: str, subfolders: bool = True, cache: Optional[ScanCache] = None,
                patterns: Iterable[str] = (), marks: Optional[ScanMarks] = None, progress: Optional[Callable[[int, int, str], None]] = None,
                cancelled: Optional[Callable[[], bool]] = None) -> List[ScanResult]:
    """Scansiona la cartella. `progress(fatti, totale, file)`; `cancelled()` per interrompere."""
    from utils import script_scan       # qui: script_scan usa i risultati definiti in questo modulo
    files = find_packages(folder, subfolders, cancelled)
    scripts = script_scan.find_scripts(folder, subfolders)
    whole = len(files) + len(scripts)
    translation_files = [f for f in files if dest and is_translation_file(f, dest, patterns)]
    index = build_translation_index(translation_files, dest, cancelled) if translation_files else {}
    idx = index_stamp(translation_files)
    results: List[ScanResult] = []
    for i, path in enumerate(files, 1):
        if cancelled and cancelled():
            break
        if marks and marks.is_marked(path):
            results.append(ScanResult(path, MARKED, note=IGNORED if marks.is_ignored(path) else ''))
            if progress:
                progress(i, whole, path)
            continue
        if is_translation_file(path, dest, patterns):
            results.append(ScanResult(path, TRANSLATION_FILE))
            if progress:
                progress(i, whole, path)
            continue
        companions: List[str] = []      # il confronto per nome non serve più: le righe si riconoscono dal contenuto (indice)
        result = cache.get(path, source, dest, companions, idx) if cache else None
        if result is None:
            result = scan_package(path, source, dest, companions, index)
            if cache:
                cache.put(result, source, dest, companions, idx)
        results.append(result)
        if progress:
            progress(i, whole, path)

    # gli script dopo i package: dei package senza testi o di traduzione non serve rileggere niente
    with_text = [r.path for r in results if r.status not in (NO_TEXT, TRANSLATION_FILE, ERROR)]
    done, texts = script_scan.ScriptDone(), {}
    nearby = script_scan.Nearby(folder, with_text)
    for i, path in enumerate(scripts, len(files) + 1):
        if cancelled and cancelled():
            break
        if marks and marks.is_marked(path):
            results.append(ScanResult(path, MARKED, note=IGNORED if marks.is_ignored(path) else ''))
        else:
            near = nearby(path)
            # se cambia uno dei package vicini, o Lingo scrive una copia nuova, lo script si ricontrolla
            seen = nearby.stamp(near, [done.path])
            result = cache.get(path, source, dest, idx=seen) if cache else None
            if result is None:
                result = script_scan.scan_script(path, source, dest, near, done, texts)
                if cache:
                    cache.put(result, source, dest, idx=seen)
                    cache.depends(path)
            results.append(result)
        if progress:
            progress(i, whole, path)
    if cache:
        cache.save()
    return results


def translation_paths(results: Iterable[ScanResult], dest: str, patterns: Iterable[str] = ()) -> List[str]:
    """I file di traduzione di un elenco, anche quelli che l'utente ha segnato a mano come tradotti."""
    patterns = list(patterns)
    return [r.path for r in results if r.status == TRANSLATION_FILE
            or r.status == MARKED and is_translation_file(r.path, dest, patterns)]


_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def note_text(note: str) -> str:
    """La nota di un risultato nella lingua dell'interfaccia.

    Nei risultati (e nella memoria della scansione, che resta su disco) le note sono scritte in una forma fissa: si
    traducono solo quando si mostrano, così cambiare lingua non obbliga a rifare la scansione.
    """
    if note == IGNORED:
        return msg('You chose to ignore this mod.')
    if note.startswith('script:'):
        doubtful, copies, how = note.split(':')[1:4]
        parts = []
        if how == 'language':
            parts.append(msg('the script seems already translated'))
        if int(doubtful):
            parts.append(msg('{} more texts of the script are to be confirmed', int(doubtful)))
        if int(copies):
            parts.append(msg('{} phrases of the script are already in the text files', int(copies)))
        return '; '.join(parts)
    note = note.replace(ONLY_CODES, msg('it contains only internal codes: there is nothing to translate'))
    note = note.replace('contiene solo la lingua di destinazione', msg('it contains only the target language'))
    note = re.sub(r'originale non presente: usata la lingua (\S+)',
                  lambda m: msg('the original is missing: the language {} was used', m.group(1)), note)
    note = re.sub(r'(\d+) righe tradotte in altri file di traduzione',
                  lambda m: msg('{} rows translated in other translation files', m.group(1)), note)
    return note.replace('traduzione anche in: ', msg('translation also in:') + ' ')


def rename_package(path: str, new_name: str) -> str:
    """Rinomina un .package nella sua cartella. Restituisce il nuovo percorso.

    Solleva ValueError (con un messaggio già leggibile) se il nome non va bene o esiste già,
    e PermissionError/OSError se il file è in uso (di solito perché il gioco è aperto).
    """
    new_name = (new_name or '').strip()
    if not new_name:
        raise ValueError(msg('The name is empty.'))
    if _BAD_NAME.search(new_name):
        raise ValueError(msg('The name contains characters that are not allowed: {}', '\\ / : * ? " < > |'))
    if not new_name.lower().endswith('.package'):
        new_name += '.package'
    target = os.path.join(os.path.dirname(path), new_name)
    if os.path.normcase(target) == os.path.normcase(path):
        raise ValueError(msg('The name is the same as before.'))
    if os.path.exists(target) and os.path.normcase(target) != os.path.normcase(path):
        raise ValueError(msg('A file with this name already exists.'))
    os.rename(path, target)
    return target


def suggested_translation_name(path: str, dest: str) -> str:
    """Nome proposto per un file di traduzione: 'Mod.package' -> 'Mod_ITA_IT.package'."""
    base = os.path.splitext(os.path.basename(path))[0]
    return base if (dest and '_' + dest.lower() in base.lower()) else f'{base}_{dest}'


LAST_LIST_VERSION = 1


def save_last_list(path: str, folder: str, subfolders: bool, results: List[ScanResult]) -> None:
    """Ricorda l'ultimo elenco, così alla riapertura si vede subito (poi si aggiorna da solo)."""
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        data = {'version': LAST_LIST_VERSION, 'folder': folder, 'subfolders': bool(subfolders), 'when': time.time(),
                'no_text': [r.path for r in results if r.status == NO_TEXT],
                'results': [asdict(r) for r in results if r.status != NO_TEXT]}
        with open(path, 'w', encoding='utf-8') as fp:
            json.dump(data, fp, ensure_ascii=False)
    except OSError:
        pass


def load_last_list(path: str, folder: str, subfolders: bool):
    """(risultati, data) dell'ultimo elenco se è della stessa cartella e delle stesse opzioni; altrimenti ([], 0)."""
    try:
        with open(path, encoding='utf-8') as fp:
            data = json.load(fp)
        if data.get('version') != LAST_LIST_VERSION or os.path.normcase(data.get('folder', '')) != os.path.normcase(folder) \
                or bool(data.get('subfolders')) != bool(subfolders):
            return [], 0
        results = []
        for item in data['results']:
            item['companions'] = tuple(item.get('companions', ()))
            results.append(ScanResult(**item))
        results.extend(ScanResult(p, NO_TEXT) for p in data.get('no_text', []))
        return results, float(data.get('when', 0))
    except (OSError, ValueError, TypeError, KeyError):
        return [], 0


def default_mods_folder() -> str:
    """Cartella dei mod di serie di The Sims 4, se esiste."""
    from PySide6.QtCore import QStandardPaths       # la cartella Documenti vera, anche se spostata o su OneDrive
    home = os.path.expanduser('~')
    documents = [QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation),
                 os.path.join(home, 'Documents'), os.path.join(home, 'OneDrive', 'Documents'),
                 os.path.join(home, 'OneDrive', 'Documenti')]
    games = ('The Sims 4', 'Die Sims 4', 'Les Sims 4', 'Los Sims 4', 'De Sims 4')     # nome della cartella secondo la lingua
    for docs in documents:
        for game in games:
            mods = os.path.join(docs, 'Electronic Arts', game, 'Mods')
            if docs and os.path.isdir(mods):
                return os.path.normpath(mods)
    return ''


def visible(results: Iterable[ScanResult], show_complete: bool = False,
            show_translations: bool = False) -> List[ScanResult]:
    """Risultati da mostrare: niente file senza testi, né (di norma) quelli completi o di traduzione."""
    skip = {NO_TEXT} | (set() if show_complete else {COMPLETE}) | (set() if show_translations else {TRANSLATION_FILE, MARKED})
    return [r for r in results if r.status not in skip]
