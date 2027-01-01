# -*- coding: utf-8 -*-

from engines import invented
import os
import operator
import gc
import json
import ntpath
import xml.etree.ElementTree as ElementTree
from json import JSONDecodeError
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication
from typing import Union, Dict, List
from pathlib import Path

from packer.dbpf import DbpfPackage
from packer.resource import ResourceID
from packer.stbl import Stbl

from .container import Container
from .recovery import recovery
from .records import MainRecord

from models.main import Model, ProxyModel

from singletons.config import config
from singletons.interface import interface
from singletons.messages import msg
from singletons.signals import progress_signals, window_signals
from singletons.state import app_state
from singletons.undo import undo
from ts4script import SCRIPT_TYPE, Ts4Error, write_script
from utils.app_log import log
from utils.functions import text_to_stbl, compare, fnv64, prettify
from utils.safe_write import keep_backup, replacing
from utils.script_scan import ScriptDone
from utils.verify import verify_package
from utils.constants import *


class StorageSignals(QObject):
    loaded = Signal(list)
    closed = Signal(str)
    cleared = Signal()


def foreign_network_path(path: str, bundle: str) -> bool:
    """Vero se il percorso punta a un computer di rete diverso da quello in cui sta l'elenco: aprirlo farebbe
    presentare le credenziali di Windows a un server scelto da chi ha scritto il file."""
    drive = ntpath.splitdrive(path.replace('/', '\\'))[0].lower()
    if not drive.startswith('\\\\'):
        return False
    own = ntpath.splitdrive(ntpath.abspath(bundle))[0].lower()
    return drive != own


class PackagesStorage:

    def __init__(self) -> None:
        self.packages: List[Container] = []

        self.model = Model()
        self.proxy = ProxyModel()
        self.proxy.setSourceModel(self.model)

        self.signals = StorageSignals()

    def find(self, key: str) -> Union[Container, None]:
        for package in self.packages:
            if package.key == key:
                return package
        return None

    def exists(self, key: str) -> bool:
        package = self.find(key)
        return package is not None

    @property
    def current_package(self) -> Container:
        key = app_state.current_package
        return self.find(key) if key else None

    @property
    def current_instance(self) -> int:
        return app_state.current_instance

    @property
    def modified(self) -> bool:
        for package in self.packages:
            if package.modified:
                return True
        return False

    @property
    def enabled(self) -> bool:
        return len(self.packages) > 0

    @property
    def multiplied(self) -> bool:
        return len(self.packages) > 1

    def modify(self, state: bool = True) -> None:
        for package in self.packages:
            package.modify(state)

    def items(self, key: str = None, instance: int = 0) -> List[MainRecord]:
        items = self.model.items

        if key or instance:
            if instance > 0:
                items = [i for i in items if i.instance == instance]
            elif key:
                items = [i for i in items if i.package == key]

        else:
            package_key = app_state.current_package
            package_instance = app_state.current_instance

            if package_instance > 0:
                items = [i for i in items if i.instance == package_instance]
            elif package_key:
                items = [i for i in items if i.package == package_key]

        return items

    def load(self, files: Union[list, str], added: bool = False, existing: dict = None) -> None:
        """`existing` {tabella: {id: testo}}: traduzione gia' fatta in un altro file, per le righe che il dizionario non ha."""
        if not isinstance(files, list):
            files = [files]

        log.info('Apertura di %d file%s: %s%s', len(files), ' (aggiunti)' if added else '',
                 ', '.join(os.path.basename(f) for f in files[:8]), ' ...' if len(files) > 8 else '')

        if not added:
            self.close()

        if len(files) > 1:
            progress_signals.initiate.emit(interface.text('System', 'Opening files...'), 0)
        else:
            progress_signals.initiate.emit(interface.text('System', 'Opening file...'), 0)

        idx_all = len(self) + 1

        loaded = []
        items = []
        empty = []
        notes = []
        broken = []
        unsupported = []

        dictionaries_storage = app_state.dictionaries_storage
        strong_dict = config.value('dictionaries', 'strong')
        group_original = config.value('group', 'original')
        group_highbit = config.value('group', 'highbit')

        # gli script per ultimi: le frasi uguali a quelle del .package ne prendono la traduzione
        for file in sorted(files, key=lambda f: f.lower().endswith('.ts4script')):
            package = Container(file)

            if self.exists(package.key):
                continue

            try:
                strings = package.open()
            except Ts4Error as e:
                log.warning('Script non supportato: %s (%s)', package.fullname, e)
                unsupported.append(package.fullname)
                continue
            except Exception as e:      # un file rovinato (o costruito apposta) non deve fermare il programma
                log.warning('File illeggibile, lo salto: %s (%s)', package.fullname, e)
                broken.append(package.fullname)
                continue
            if strings and package.source_note:
                notes.append((package.fullname,) + tuple(package.source_note))

            if strings:
                progress_signals.initiate.emit(
                    interface.text('System', 'Opening file {}...').format(package.fullname),
                    len(strings) / 100)

                for i, string in enumerate(strings):
                    if i % 100 == 0:
                        progress_signals.increment.emit()

                    flag = FLAG_UNVALIDATED

                    rid = string[0]
                    sid = string[1]
                    source = text_to_stbl(string[2])
                    dest = text_to_stbl(string[3])
                    comment = string[4]
                    line_source = string[5]
                    line_instance = string[5]
                    old = None

                    if package.is_script:
                        dest, flag, comment = self.__script_row(package, sid, source, strong_dict, items)
                    elif not package.is_package:
                        flag = FLAG_TRANSLATED if dest != source else FLAG_UNVALIDATED
                    else:
                        if dest != source:            # la traduzione è già dentro il file: c'è, va solo convalidata
                            flag = FLAG_TRANSLATED
                        _translated = dictionaries_storage.search(sid=sid)
                        if _translated:
                            translated = [t for t in _translated if t[0].lower() == package.name.lower()]
                            if not translated and not strong_dict:
                                translated = _translated
                            if translated:
                                tr = translated[0]
                                dest = tr[2]
                                comment = tr[3]
                                flag = FLAG_TRANSLATED
                                if len(translated) > 1:
                                    flag = FLAG_PROGRESS
                                if not compare(tr[1], source):
                                    old = tr[1]
                        elif not strong_dict:
                            _translated = dictionaries_storage.search(source=source)
                            if _translated:
                                dest = _translated[0]
                                flag = FLAG_TRANSLATED
                                if len(_translated) > 1:
                                    flag = FLAG_PROGRESS

                        if existing and flag == FLAG_UNVALIDATED and dest == source:
                            there = text_to_stbl(existing.get(rid.base_instance, {}).get(sid) or '')
                            if there and there != source:
                                dest, flag = there, FLAG_TRANSLATED

                    if dest != source and invented.fake_sim(source, dest):
                        flag = FLAG_PROGRESS                  # anche se arriva da un dizionario: non passa per buona

                    __rid = rid
                    if not group_original:
                        __rid = rid.convert_group(highbit=group_highbit)

                    items.append(MainRecord(
                        idx_all,
                        sid,
                        __rid.instance,
                        __rid.group,
                        source,
                        dest,
                        flag,
                        __rid,
                        rid,
                        package.key,
                        old,
                        None,
                        (i + 1, line_source, i + 4, line_instance + 3),
                        comment
                    ))
                    idx_all += 1

                self.packages.append(package)
                loaded.append(package.key)

            else:
                empty.append(package.name)

        if items:
            self.model.append(items)

        progress_signals.finished.emit()

        if broken:
            window_signals.message.emit(
                interface.text('Messages', 'These files are damaged or not readable and were skipped:')
                + '\n\n' + '\n'.join(broken))

        if unsupported:
            window_signals.message.emit(
                interface.text('Script', 'These scripts are damaged or made in a way Lingo does not support, '
                                         'and were not opened. Nothing was changed.') + '\n\n' + '\n'.join(unsupported))

        if empty:
            if len(files) == 1:
                window_signals.message.emit(interface.text('Messages', 'Not found text records in this file!'))
            elif len(files) == len(empty):
                window_signals.message.emit(interface.text('Messages', 'Not found text records in this files!'))
            else:
                names = "\n".join(empty)
                window_signals.message.emit(
                    interface.text('Messages', 'Not found text records in following files:') + "\n\n{}".format(names))

        if notes:
            # il file non ha la lingua originale scelta: si dice quale è stata usata, senza che l'utente debba indovinarlo
            text = interface.text('Messages', 'The language chosen as original is missing in:')
            for name, wanted, used in notes:
                text += '\n\n' + interface.text('Messages', '{file}: there is no {wanted}, the text of {used} was used instead.').format(
                    file=name, wanted=wanted, used=used)
            text += '\n\n' + interface.text('Messages', 'You can change the original language in Options.')
            window_signals.message.emit(text)

        self.signals.loaded.emit(loaded)

    def __script_row(self, package, sid, source, strong_dict, opened) -> tuple:
        """(traduzione, stato, commento) di una riga di uno script. Il numero della riga nasce dal testo, quindi
        dal dizionario vale solo la voce con lo stesso originale."""
        dictionaries = app_state.dictionaries_storage
        found = [t for t in dictionaries.search(sid=sid) if compare(t[1], source)]
        found.sort(key=lambda t: t[0].lower() != package.name.lower())
        if found:
            return found[0][2], FLAG_TRANSLATED, found[0][3]
        comment = self.doubt_note(package.doubtful.get(sid))
        # la stessa frase già tradotta in un file di testi aperto insieme
        for record in opened + self.model.items:
            if record[RECORD_MAIN_RESOURCE].type != SCRIPT_TYPE and record[RECORD_MAIN_SOURCE] == source \
                    and record[RECORD_MAIN_TRANSLATE] != source:
                return record[RECORD_MAIN_TRANSLATE], FLAG_PROGRESS if comment else FLAG_TRANSLATED, comment
        if not strong_dict:
            known = dictionaries.search(source=source)
            if known:
                return known[0], FLAG_PROGRESS if comment or len(known) > 1 else FLAG_TRANSLATED, comment
        return source, FLAG_PROGRESS if comment else FLAG_UNVALIDATED, comment

    @staticmethod
    def doubt_note(reason: str) -> str:
        if not reason:
            return ''
        notes = {
            'word': 'To be confirmed: a single word, the mod might need it to work.',
            'plural': 'To be confirmed: the %s stuck to a word is the English plural. Keep it, or write %.0s.',
            'unclear': 'To be confirmed: it may be a technical text or a piece of a sentence.',
        }
        return interface.text('Script', notes[reason])

    def doubtful(self, item) -> bool:
        """Riga di uno script ancora da confermare: la traduzione di tutto il file non la tocca."""
        package = self.find(item.package)
        return package is not None and item.id in package.doubtful and item.translate == item.source

    @property
    def scripts(self) -> List[Container]:
        return [p for p in self.packages if p.is_script]

    def save_script(self, package: Container, target: str) -> tuple:
        """Copia tradotta dello script. Le righe da rivedere restano in inglese.
        Restituisce (testi scritti, rifiutati, da rivedere)."""
        rows = self.items(key=package.key)
        ready = (FLAG_TRANSLATED, FLAG_VALIDATED, FLAG_REPLACED)
        translations = {package.script_texts[i.id]: i.translate for i in rows if i.flag in ready}
        waiting = sum(1 for i in rows if i.flag == FLAG_PROGRESS and i.translate != i.source)
        written, refused = write_script(package.path, target, translations)
        # la scansione di Mods riconosce questa copia: quante frasi sicure sono rimaste in inglese
        sure = [i for i in rows if package.script_texts[i.id] and i.id not in package.doubtful]
        left = sum(1 for i in sure if i.flag not in ready or i.translate == i.source
                   or package.script_texts[i.id] in refused)
        ScriptDone().record(target, left)
        return written, refused, waiting

    def load_bundle(self, filename: str) -> None:
        if not os.path.exists(filename):
            return

        with open(filename, 'r', encoding='utf-8') as fp:
            content = fp.read()

        try:
            parser = ElementTree.XMLParser(encoding='utf-8')
            tree = ElementTree.fromstring(content, parser=parser)
        except ElementTree.ParseError:
            return

        files = []
        refused = []

        if tree.findall('Content/File'):
            prefix = tree.find('Content').get('prefix')
            prefix = prefix if prefix else ''
            for s in tree.findall('Content/File'):
                raw = os.path.join(prefix, s.get('path') or '')
                if foreign_network_path(raw, filename):
                    refused.append(raw)
                else:
                    files.append(os.path.abspath(raw))

        if refused:
            log.warning('Elenco: %d percorsi di rete ignorati', len(refused))
            window_signals.message.emit(
                interface.text('Messages', 'Network paths in the list were ignored for safety:')
                + '\n\n' + '\n'.join(refused[:10]))

        if files:
            self.load(files)

    def save_bundle(self, filename: str) -> None:
        root = ElementTree.Element('XMLPackages')
        content = ElementTree.SubElement(root, 'Content')

        packages = [str(Path(p.path).resolve()) for p in self.packages]
        packages.sort()

        try:
            common_prefix = os.path.commonpath(packages)
            content.set('prefix', str(common_prefix))
        except ValueError:
            common_prefix = None

        for f in packages:
            relative_path = Path(f).relative_to(common_prefix) if common_prefix else f
            string = ElementTree.SubElement(content, 'File')
            string.set('path', str(relative_path))

        with open(filename, 'wb') as fp:
            fp.write(prettify(root))

    def get_stbl(self, convert: bool = True) -> Dict[ResourceID, Stbl]:
        stbl = {}

        items = sorted(self.model.items, key=operator.itemgetter(RECORD_MAIN_INDEX), reverse=False)

        experemental = config.value('save', 'experemental')

        for item in items:
            rid = item.resource
            if rid.type == SCRIPT_TYPE:      # le righe degli script si salvano nello script, non in un .package
                continue

            if convert and experemental:
                if item.flag == FLAG_UNVALIDATED:
                    continue
                rid = ResourceID(group=rid.group,
                                 type=rid.type,
                                 instance=fnv64('translator:' + os.path.abspath('.') + rid.str_instance))

            rid = rid.convert_instance()
            if rid not in stbl:
                stbl[rid] = Stbl(rid)

            stbl[rid].add(item.id, item.translate)

        return stbl

    def save(self, path):
        stbl = self.get_stbl()

        progress_signals.initiate.emit(
            interface.text('System', 'Saving package {}...').format(os.path.basename(path)),
            len(stbl.keys()))

        try:
            with replacing(path) as tmp, DbpfPackage.write(tmp) as outpkg:
                for rid, inst in stbl.items():
                    outpkg.put(rid, inst.binary)
                    progress_signals.increment.emit()
        finally:
            progress_signals.finished.emit()

        self.verify_saved(path, {(r.group, r.instance): s.count for r, s in stbl.items()})

    def finalize(self, fpath, tpath):
        fpath = os.path.abspath(fpath)
        tpath = os.path.abspath(tpath)

        if not os.path.exists(fpath):
            return

        stbl = self.get_stbl(convert=False)
        expected = dict(stbl)     # il ciclo sotto svuota 'stbl': per la verifica serve l'elenco completo

        with open(fpath, 'rb') as f:
            magic = f.read(4)

        if magic == b'DBPF':
            if config.value('save', 'backup') and fpath.lower() == tpath.lower():
                keep_backup(fpath)

            # si legge dal mod e si scrive accanto: il mod si sostituisce solo quando quello nuovo e' completo
            with replacing(tpath) as tmp:
                dbfile = outpkg = None
                try:
                    dbfile = DbpfPackage(fpath, mode='r')
                    outpkg = DbpfPackage(tmp, mode='w')

                    instances = dbfile.search()

                    progress_signals.initiate.emit(
                        interface.text('System', 'Saving package {}...').format(os.path.basename(tpath)),
                        len(instances))

                    language_dest = config.value('translation', 'destination')

                    for rid in instances:
                        if rid.language == language_dest:
                            for r, s in stbl.items():
                                if r.group == rid.group and r.instance == rid.instance:
                                    outpkg.put(r, s.binary)
                                    del stbl[r]
                                    break
                        else:
                            content = dbfile[rid].content
                            if content:
                                outpkg.put(rid, content)

                        progress_signals.increment.emit()

                    for rid, s in stbl.items():
                        outpkg.put(rid, s.binary)

                    outpkg.commit()
                    outpkg = None
                finally:
                    for package in (dbfile, outpkg):
                        if package is not None:
                            package.close()
                    progress_signals.finished.emit()

            self.verify_saved(tpath, {(r.group, r.instance): s.count for r, s in expected.items()})

    @staticmethod
    def verify_saved(path: str, expected: dict) -> list:
        """Riapre il pacchetto appena scritto; se qualcosa non torna lo dice all'utente (se va tutto bene, tace)."""
        try:
            problems = verify_package(path, expected, config.value('translation', 'destination'))
        except Exception as exc:     # la verifica non deve mai rovinare un salvataggio riuscito
            problems = [msg('the check failed ({})', exc)]
        if problems:
            text = interface.text('Messages', 'The file was saved, but the check found problems:') + '\n\n'
            text += '\n'.join('• ' + p for p in problems)
            text += '\n\n' + interface.text('Messages', 'See the README, section "The game does not load the translation".')
            window_signals.message.emit(text)
        return problems

    def close(self) -> None:
        if not self.packages:
            return

        package_key = app_state.current_package

        if package_key and len(self.packages) > 1:
            undo.clean(package_key)
            recovery.forget(package_key)

            items = []

            idx = 1
            for item in self.model.items:
                if item.package != package_key:
                    item.idx = idx
                    items.append(item)
                    idx += 1
                else:
                    item.clear()

            self.model.replace(items)

            self.packages = [p for p in self.packages if p.key != package_key]

            self.signals.closed.emit(package_key)

        else:
            undo.clean()
            for package in self.packages:
                recovery.forget(package.key)
            self.model.clear()
            self.packages.clear()
            self.signals.cleared.emit()

        gc.collect()

    def __len__(self) -> int:
        return sum(len(p) for p in self.packages)

    @staticmethod
    def check_package(path):
        if not os.path.exists(path):
            return False

        with DbpfPackage.read(path) as dbfile:
            stbl = dbfile.search_stbl()
            return len(stbl) > 0

    @staticmethod
    def check_stbl(path):
        if not os.path.exists(path):
            return False

        with open(path, 'rb') as f:
            if f.read(4) == b'STBL':
                return True

        return False

    @staticmethod
    def check_xml(path):
        if not os.path.exists(path):
            return False

        with open(path, 'r', encoding='utf-8') as fp:
            content = fp.read()
            try:
                parser = ElementTree.XMLParser(encoding='utf-8')
                tree = ElementTree.fromstring(content, parser=parser)
                if tree.findall('TextStringDefinitions/TextStringDefinition') or tree.findall('Content/Table/String'):
                    return True
            except ElementTree.ParseError:
                return False

        return False

    @staticmethod
    def check_json(path):
        if not os.path.exists(path):
            return False

        with open(path, 'r', encoding='utf-8') as fp:
            try:
                content = json.load(fp)
            except JSONDecodeError:
                return False

            entries = content.get('Entries', None)

            if entries:
                return True

        return False

    @staticmethod
    def check_binary(path):
        if not os.path.exists(path):
            return False

        try:
            with open(path, 'rb') as fp:
                header = fp.read(4)
                if header == b'STBL':
                    return True
        except (IOError, OSError):
            return False

        return False

    @staticmethod
    def read_package(path):
        if not os.path.exists(path):
            return {}

        table = {}

        language_dest = config.value('translation', 'destination')

        with DbpfPackage.read(path) as dbfile:
            for rid in dbfile.search_stbl():
                if rid.language == language_dest:
                    stbl = Stbl(rid=rid, value=dbfile[rid].content)
                    for sid, value in stbl.strings.items():
                        if value:
                            QApplication.processEvents()
                            table[sid] = value

        return table

    @staticmethod
    def read_stbl(path):
        if not os.path.exists(path):
            return {}

        table = {}

        with open(path, 'rb') as fp:
            filename = os.path.basename(path)
            filename = os.path.splitext(filename)[0]
            stbl = Stbl(ResourceID.from_string(filename), value=fp.read())
            for sid, value in stbl.strings.items():
                if value:
                    QApplication.processEvents()
                    table[sid] = value

        return table

    @staticmethod
    def read_xml(path):
        if not os.path.exists(path):
            return {}

        with open(path, 'r', encoding='utf-8') as fp:
            content = fp.read()

        try:
            parser = ElementTree.XMLParser(encoding='utf-8')
            tree = ElementTree.fromstring(content, parser=parser)
        except ElementTree.ParseError:
            return {}

        table = {}

        if tree.findall('TextStringDefinitions/TextStringDefinition'):
            for s in tree.findall('TextStringDefinitions/TextStringDefinition'):
                QApplication.processEvents()
                sid = int(s.get('InstanceID'), 16)
                source = text_to_stbl(s.get('TextString'))
                table[sid] = source
        else:
            for s in tree.findall('Content/Table/String'):
                QApplication.processEvents()
                dest = s.find('Dest')
                if dest is not None and dest.text:            # non tradotta: non deve svuotare la riga
                    table[int(s.get('id'), 16)] = text_to_stbl(dest.text)

        return table

    @staticmethod
    def read_json(path):
        if not os.path.exists(path):
            return {}

        try:
            with open(path, 'r', encoding='utf-8') as fp:
                content = json.load(fp)
        except JSONDecodeError:
            return {}

        entries = content.get('Entries', None)

        if not entries:
            return {}

        table = {}

        for entry in entries:
            QApplication.processEvents()
            sid = int(entry['Key'], 16)
            source = text_to_stbl(entry['Value'])
            table[sid] = source

        return table

    @staticmethod
    def read_binary(path):
        if not os.path.exists(path):
            return {}

        try:
            with open(path, 'rb') as fp:
                rid = ResourceID(group=0x80000000, instance=0x00000000, type=0x220557DA)
                stbl = Stbl(rid, fp.read())
                return stbl.strings
        except (IOError, OSError, Exception):
            return {}


packages_storage = PackagesStorage()
