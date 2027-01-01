# -*- coding: utf-8 -*-

import os
import json
import operator
import xml.etree.ElementTree as ElementTree
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QMessageBox
from typing import List

from packer.stbl import Stbl

from storages.records import MainRecord

from .ui.export_dialog import Ui_ExportDialog

from singletons.interface import interface
from singletons.signals import progress_signals
from singletons.state import app_state
from utils.functions import opendir, save_xml, save_stbl, text_to_stbl, text_to_edit, prettify, save_json, save_binary
from utils.app_log import log
from ts4script import SCRIPT_TYPE
from utils.constants import *


class ExportDialog(QDialog, Ui_ExportDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)

        self.__export = -1

        self.cb_current_instance.clicked.connect(self.current_instance_click)
        self.cb_separate_instances.clicked.connect(self.separate_instances_click)
        self.cb_separate_packages.clicked.connect(self.separate_packages_click)

        self.btn_export.clicked.connect(self.export_click)
        self.btn_cancel.clicked.connect(self.cancel_click)

        self.retranslate()

    def retranslate(self):
        self.setWindowTitle(interface.text('ExportDialog', 'Export translate'))
        self.gb_rec.setTitle(interface.text('ExportDialog', 'Exported records'))
        self.rb_all.setText(interface.text('ExportDialog', 'Everything'))
        self.rb_translated.setText(interface.text('ExportDialog', 'Everything but untranslated strings'))
        self.rb_untranslated.setText(interface.text('ExportDialog', 'Only untranslated strings'))
        self.rb_selection.setText(interface.text('ExportDialog', 'Selection only'))
        self.cb_current_instance.setText(interface.text('ExportDialog', 'Only selected instance'))
        self.cb_separate_instances.setText(interface.text('ExportDialog', 'Each instance as a separate file'))
        self.cb_separate_packages.setText(interface.text('ExportDialog', 'Each package as a separate file'))
        self.btn_export.setText(interface.text('ExportDialog', 'Export'))
        self.btn_cancel.setText(interface.text('ExportDialog', 'Cancel'))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.__export = -1

    def current_instance_click(self):
        if self.cb_current_instance.isChecked():
            self.cb_separate_instances.setChecked(False)
            self.cb_separate_instances.setEnabled(False)
            self.cb_separate_packages.setChecked(False)
            self.cb_separate_packages.setEnabled(False)
        else:
            self.cb_separate_instances.setEnabled(True)
            self.cb_separate_packages.setEnabled(True)

    def separate_instances_click(self):
        if self.cb_separate_instances.isChecked():
            self.cb_current_instance.setChecked(False)
            self.cb_current_instance.setEnabled(False)
            self.cb_separate_packages.setChecked(False)
            self.cb_separate_packages.setEnabled(False)
        else:
            self.cb_current_instance.setEnabled(True)
            self.cb_separate_packages.setEnabled(True)

    def separate_packages_click(self):
        if self.cb_separate_packages.isChecked():
            self.cb_current_instance.setChecked(False)
            self.cb_current_instance.setEnabled(False)
            self.cb_separate_instances.setChecked(False)
            self.cb_separate_instances.setEnabled(False)
        else:
            self.cb_current_instance.setEnabled(True)
            self.cb_separate_instances.setEnabled(True)

    def stbl(self):
        self.__exec(EXPORT_STBL)

    def xml(self):
        self.__exec(EXPORT_XML)

    def xml_dp(self):
        self.__exec(EXPORT_XML_DP)

    def json_s4s(self):
        self.__exec(EXPORT_JSON_S4S)

    def binary_s4s(self):
        self.__exec(EXPORT_BINARY_S4S)

    def __exec(self, export: int):
        self.__export = export

        self.cb_current_instance.setVisible(False)
        self.cb_separate_instances.setVisible(False)
        self.cb_separate_packages.setVisible(False)

        package = app_state.packages_storage.current_package
        instance = app_state.packages_storage.current_instance

        if package is not None and instance > 0 and len(package.instances) > 1:
            self.cb_current_instance.setVisible(True)

        if self.__export != EXPORT_STBL:
            if not package or len(package.instances) > 1:
                self.cb_separate_instances.setVisible(True)

            if not package:
                self.cb_separate_packages.setVisible(True)

        self.show_counts()
        self.setMinimumHeight(0)
        self.adjustSize()
        self.setMinimumSize(self.size())

        self.exec()

    def included(self, item: MainRecord) -> bool:
        """La riga rientra nella scelta fatta? (La selezione esporta sempre tutte le righe selezionate.)"""
        if self.rb_all.isChecked() or self.rb_selection.isChecked():
            return True
        if self.rb_untranslated.isChecked():
            return item.flag == FLAG_UNVALIDATED
        return item.flag != FLAG_UNVALIDATED

    def show_counts(self):
        """Accanto a ogni scelta quante righe uscirebbero: si vede prima se il file sarà completo o no."""
        self.retranslate()
        items = app_state.packages_storage.items()
        untranslated = sum(1 for i in items if i.flag == FLAG_UNVALIDATED)
        for button, count in ((self.rb_all, len(items)), (self.rb_translated, len(items) - untranslated),
                              (self.rb_untranslated, untranslated),
                              (self.rb_selection, len(app_state.tableview.selected_items()))):
            button.setText(f'{button.text()} ({count})')

    def __nothing_to_export(self):
        QMessageBox.information(self, self.windowTitle(),
                                interface.text('ExportDialog', 'There are no strings to export with this choice.'))

    def export(self):
        filename = None
        directory = None

        pool = app_state.tableview.selected_items() if self.rb_selection.isChecked() \
            else app_state.packages_storage.items()
        if not any(self.included(i) for i in pool):
            self.__nothing_to_export()
            return

        current_instance = self.cb_current_instance.isVisible() and self.cb_current_instance.isChecked()
        separate_instances = self.cb_separate_instances.isVisible() and self.cb_separate_instances.isChecked()
        separate_packages = self.cb_separate_packages.isVisible() and self.cb_separate_packages.isChecked()

        if self.rb_selection.isChecked():
            items = app_state.tableview.selected_items()
        else:
            items = app_state.packages_storage.items()

        package = app_state.packages_storage.current_package
        instance = app_state.packages_storage.current_instance

        if self.rb_selection.isChecked():
            instances = {i.instance for i in items}
            packages = {i.package for i in items}

            one_instance = len(instances) == 1
            one_package = len(packages) == 1

            item = items[0] if items else None

            if self.__export == EXPORT_STBL:
                if one_instance:
                    if item:
                        filename = save_stbl(item.resource.filename)
                else:
                    directory = opendir()
            else:
                if separate_instances or separate_packages:
                    directory = opendir()
                else:
                    if one_instance:
                        if item:
                            if self.__export == EXPORT_JSON_S4S:
                                filename = save_json(item.resource.filename)
                            elif self.__export == EXPORT_BINARY_S4S:
                                filename = save_binary(item.resource.filename)
                            else:
                                filename = save_xml(item.resource.filename)
                    elif one_package and package:
                        if item:
                            if self.__export == EXPORT_JSON_S4S:
                                filename = save_json(package.name)
                            elif self.__export == EXPORT_BINARY_S4S:
                                filename = save_binary(package.name)
                            else:
                                filename = save_xml(package.name)
                    else:
                        directory = opendir()

        else:
            one_instance = package is not None and instance > 0 and len(package.instances) == 1

            if self.__export == EXPORT_STBL:
                if one_instance or current_instance and package:
                    items = app_state.packages_storage.items(instance=instance)
                    item = items[0] if items else None
                    if item:
                        filename = save_stbl(item.resource.filename)
                else:
                    directory = opendir()
            else:
                if separate_instances or separate_packages:
                    directory = opendir()
                else:
                    if one_instance or current_instance and package:
                        items = app_state.packages_storage.items(instance=instance)
                        item = items[0] if items else None
                        if item:
                            if self.__export == EXPORT_JSON_S4S:
                                filename = save_json(item.resource.filename)
                            elif self.__export == EXPORT_BINARY_S4S:
                                filename = save_binary(item.resource.filename)
                            else:
                                filename = save_xml(item.resource.filename)
                    elif package:
                        items = app_state.packages_storage.items(key=package.key)
                        if self.__export == EXPORT_JSON_S4S:
                            filename = save_json(package.name)
                        elif self.__export == EXPORT_BINARY_S4S:
                            filename = save_binary(package.name)
                        else:
                            filename = save_xml(package.name)
                    else:
                        if self.__export == EXPORT_JSON_S4S:
                            filename = save_json('translate_merged')
                        elif self.__export == EXPORT_BINARY_S4S:
                            filename = save_binary('translate_merged')
                        else:
                            filename = save_xml('translate_merged')

        items = sorted((i for i in items if self.included(i)), key=operator.itemgetter(RECORD_MAIN_INDEX), reverse=False)

        if (filename or directory) and not items:
            self.__nothing_to_export()
            return

        if filename or directory:
            choice = next(n for n in ('all', 'translated', 'untranslated', 'selection') if getattr(self, 'rb_' + n).isChecked())
            log.info('Esportazione: formato %s, scelta %s, %d righe', self.__export, choice, len(items))
            progress_signals.initiate.emit(interface.text('System', 'Exporting translate...'), len(items) / 100)

            if self.__export == EXPORT_XML:
                self.export_xml(items, filename=filename, directory=directory)
            elif self.__export == EXPORT_XML_DP:
                self.export_xml_dp(items, filename=filename, directory=directory)
            elif self.__export == EXPORT_JSON_S4S:
                self.export_json_s4s(items, filename=filename, directory=directory)
            elif self.__export == EXPORT_BINARY_S4S:
                self.export_binary_s4s(items, filename=filename, directory=directory)
            else:
                self.export_stbl(items, filename=filename, directory=directory)

            progress_signals.finished.emit()

    def export_click(self):
        self.export()
        self.close()

    def cancel_click(self):
        self.close()

    def export_stbl(self, items: List[MainRecord], directory: str = None, filename: str = None) -> None:
        items = [i for i in items if i.resource.type != SCRIPT_TYPE]
        stbl = {}

        for i, item in enumerate(items):
            if i % 100 == 0:
                progress_signals.increment.emit()


            rid = item.resource.convert_instance()

            if rid not in stbl:
                stbl[rid] = Stbl(rid)

            stbl[rid].add(item.id, item.translate)

        if filename:
            for rid, inst in stbl.items():
                with open(filename, 'wb') as fp:
                    fp.write(inst.binary)
                break
        elif directory:
            for rid, inst in stbl.items():
                filename = os.path.join(directory, rid.filename + '.stbl')
                with open(filename, 'wb') as fp:
                    fp.write(inst.binary)

    def export_xml(self, items: List[MainRecord], directory: str = None, filename: str = None) -> None:
        items = [i for i in items if i.resource.type != SCRIPT_TYPE]
        root = ElementTree.Element('STBLXMLResources')
        content = ElementTree.SubElement(root, 'Content')

        packages = {}
        tables = {}

        separate_packages = self.cb_separate_packages.isVisible() and self.cb_separate_packages.isChecked()

        for i, item in enumerate(items):
            if i % 100 == 0:
                progress_signals.increment.emit()


            rid = item.resource.convert_instance()

            if separate_packages:
                if item.package not in packages:
                    packages[item.package] = {}

                if rid not in packages[item.package]:
                    packages[item.package][rid] = ElementTree.SubElement(content, 'Table')
                    packages[item.package][rid].set('instance', rid.str_instance)
                    packages[item.package][rid].set('group', rid.str_group)

                string = ElementTree.SubElement(packages[item.package][rid], 'String')

            else:
                if rid not in tables:
                    tables[rid] = ElementTree.SubElement(content, 'Table')
                    tables[rid].set('instance', rid.str_instance)
                    tables[rid].set('group', rid.str_group)

                string = ElementTree.SubElement(tables[rid], 'String')

            string.set('id', '{id:08x}'.format(id=item.id))

            _source = ElementTree.SubElement(string, 'Source')
            _source.text = text_to_edit(item.source)

            _dest = ElementTree.SubElement(string, 'Dest')
            _dest.text = text_to_edit(item.translate)

            if item.comment:
                _comment = ElementTree.SubElement(string, 'Comment')
                _comment.text = item.comment

        if filename:
            with open(filename, 'wb') as fp:
                fp.write(prettify(root))
        elif directory:
            if separate_packages:
                for key, tables in packages.items():
                    package = app_state.packages_storage.find(key)
                    filename = os.path.join(directory, package.name + '.xml')
                    content.clear()
                    for rid, table in tables.items():
                        content.append(table)
                    with open(filename, 'wb') as fp:
                        fp.write(prettify(root))
            else:
                for rid, table in tables.items():
                    filename = os.path.join(directory, rid.filename + '.xml')
                    content.clear()
                    content.append(table)
                    with open(filename, 'wb') as fp:
                        fp.write(prettify(root))

    def export_xml_dp(self, items: List[MainRecord], directory: str = None, filename: str = None) -> None:
        items = [i for i in items if i.resource.type != SCRIPT_TYPE]
        root = ElementTree.Element('StblData')
        content = ElementTree.SubElement(root, 'TextStringDefinitions')

        packages = {}
        tables = {}

        separate_packages = self.cb_separate_packages.isVisible() and self.cb_separate_packages.isChecked()

        for i, item in enumerate(items):
            if i % 100 == 0:
                progress_signals.increment.emit()


            rid = item.resource.convert_instance()

            if separate_packages:
                if item.package not in packages:
                    packages[item.package] = {}
                if rid not in packages[item.package]:
                    packages[item.package][rid] = []
                strings = packages[item.package][rid]
            else:
                if rid not in tables:
                    tables[rid] = []
                strings = tables[rid]

            string = ElementTree.SubElement(content, 'TextStringDefinition')
            string.set('InstanceID', '0x{id:08X}'.format(id=item.id))
            string.set('TextString', text_to_stbl(item.translate))

            strings.append(string)

        if filename:
            with open(filename, 'wb') as fp:
                fp.write(prettify(root))
        elif directory:
            if separate_packages:
                for key, tables in packages.items():
                    package = app_state.packages_storage.find(key)
                    filename = os.path.join(directory, package.name + '.xml')
                    content.clear()
                    for rid, strings in tables.items():
                        content.extend(strings)
                    with open(filename, 'wb') as fp:
                        fp.write(prettify(root))
            else:
                for rid, strings in tables.items():
                    filename = os.path.join(directory, rid.filename + '.xml')
                    content.clear()
                    content.extend(strings)
                    with open(filename, 'wb') as fp:
                        fp.write(prettify(root))

    def export_json_s4s(self, items: List[MainRecord], directory: str = None, filename: str = None) -> None:
        items = [i for i in items if i.resource.type != SCRIPT_TYPE]
        all_entries = []
        packages = {}
        tables = {}

        separate_packages = self.cb_separate_packages.isVisible() and self.cb_separate_packages.isChecked()

        for i, item in enumerate(items):
            if i % 100 == 0:
                progress_signals.increment.emit()


            rid = item.resource.convert_instance()

            if separate_packages:
                if item.package not in packages:
                    packages[item.package] = {}
                if rid not in packages[item.package]:
                    packages[item.package][rid] = []
                entries = packages[item.package][rid]
            else:
                if rid not in tables:
                    tables[rid] = []
                entries = tables[rid]

            entry = {
                'Key': '0x{id:08X}'.format(id=item.id),
                'Value': text_to_stbl(item.translate)
            }

            all_entries.append(entry)
            entries.append(entry)

        if filename:
            rid = items[0].resource.convert_instance()
            with open(filename, 'w', encoding='utf-8') as fp:
                fp.write(json.dumps({
                    'Locale': rid.language,
                    'Entries': all_entries,
                }, indent=2, ensure_ascii=False))
        elif directory:
            if separate_packages:
                for key, tables in packages.items():
                    package = app_state.packages_storage.find(key)
                    filename = os.path.join(directory, package.name + '.json')
                    rid = None
                    table_entries = []
                    for rid, entries in tables.items():
                        table_entries.extend(entries)
                    with open(filename, 'w', encoding='utf-8') as fp:
                        fp.write(json.dumps({
                            'Locale': rid.language,
                            'Entries': table_entries
                        }, indent=2, ensure_ascii=False))
            else:
                for rid, entries in tables.items():
                    filename = os.path.join(directory, rid.filename + '.json')
                    with open(filename, 'w', encoding='utf-8') as fp:
                        fp.write(json.dumps({
                            'Locale': rid.language,
                            'Entries': entries
                        }, indent=2, ensure_ascii=False))

    def export_binary_s4s(self, items: List[MainRecord], directory: str = None, filename: str = None) -> None:
        items = [i for i in items if i.resource.type != SCRIPT_TYPE]
        stbl = {}

        for i, item in enumerate(items):
            if i % 100 == 0:
                progress_signals.increment.emit()


            rid = item.resource.convert_instance()

            if rid not in stbl:
                stbl[rid] = Stbl(rid)

            stbl[rid].add(item.id, item.translate)

        if filename and stbl:
            # un file solo per tutte le tabelle, come negli altri formati: prima usciva soltanto la prima tabella
            merged = Stbl(next(iter(stbl)))
            for item in items:
                merged.add(item.id, item.translate)
            with open(filename, 'wb') as fp:
                fp.write(merged.binary)
        elif directory:
            separate_packages = self.cb_separate_packages.isVisible() and self.cb_separate_packages.isChecked()

            if separate_packages:
                packages = {}
                for i, item in enumerate(items):

                    if item.package not in packages:
                        packages[item.package] = {}

                    rid = item.resource.convert_instance()
                    if rid not in packages[item.package]:
                        packages[item.package][rid] = Stbl(rid)

                    packages[item.package][rid].add(item.id, item.translate)

                for key, tables in packages.items():
                    package = app_state.packages_storage.find(key)
                    filename = os.path.join(directory, package.name + '.binary')

                    merged_stbl = None
                    for rid, table in tables.items():
                        if merged_stbl is None:
                            merged_stbl = table
                        else:
                            for str_id, str_value in table._strings.items():
                                merged_stbl.add(str_id, str_value)

                    if merged_stbl:
                        with open(filename, 'wb') as fp:
                            fp.write(merged_stbl.binary)
            else:
                for rid, inst in stbl.items():
                    filename = os.path.join(directory, rid.filename + '.binary')
                    with open(filename, 'wb') as fp:
                        fp.write(inst.binary)
