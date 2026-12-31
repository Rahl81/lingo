# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QToolBar as ToolBar, QComboBox, QWidget, QSizePolicy
from PySide6.QtGui import QAction, QIcon

from widgets.lineedit import QCleaningLineEdit

from singletons.interface import interface
from utils import icons
from utils.constants import SEARCH_IN_BOTH, SEARCH_IN_DESTINATION, SEARCH_IN_ID, SEARCH_IN_SOURCE


class QToolBar(ToolBar):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setMovable(False)
        self.setIconSize(QSize(18, 18))
        self.setFloatable(False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)

        self.filter_validate_3 = QAction(icons.filter_icon('flag_3', 'CHIP_TRANSLATED'), None)
        self.filter_validate_3.setCheckable(True)
        self.filter_validate_3.setChecked(True)

        self.filter_validate_0 = QAction(icons.filter_icon('flag_0', 'CHIP_UNVALIDATED'), None)
        self.filter_validate_0.setCheckable(True)
        self.filter_validate_0.setChecked(True)

        self.filter_validate_2 = QAction(icons.filter_icon('flag_2', 'CHIP_VALIDATED'), None)
        self.filter_validate_2.setCheckable(True)
        self.filter_validate_2.setChecked(True)

        self.filter_validate_1 = QAction(icons.filter_icon('flag_1', 'CHIP_PROGRESS'), None)
        self.filter_validate_1.setCheckable(True)
        self.filter_validate_1.setChecked(True)

        self.filter_validate_4 = QAction(icons.filter_icon('flag_diff', 'DIFFERENT'), None)
        self.filter_validate_4.setCheckable(True)

        # Solo le righe segnalate da "Controlla traduzioni" (errori e avvisi), con il loro numero accanto
        self.filter_issues = QAction(icons.filter_icon('flag_issue', 'ISSUE'), None)
        self.filter_issues.setCheckable(True)
        self.__issues = 0

        self.edt_search = FixedLineEdit()
        self.cb_search = SearchComboBox()
        self.cb_files = FilesComboBox()
        self.cb_instances = InstancesComboBox()

        self.addSeparator()
        self.addWidget(self.edt_search)
        self.addSeparator()
        self.addWidget(self.cb_search)

        self.addSeparator()

        self.addAction(self.filter_validate_3)
        self.addAction(self.filter_validate_0)
        self.addAction(self.filter_validate_2)
        self.addAction(self.filter_validate_1)

        self.addSeparator()

        self.addAction(self.filter_issues)
        self.widgetForAction(self.filter_issues).setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addAction(self.filter_validate_4)

        self.addSeparator()

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.addWidget(spacer)

        self.addWidget(self.cb_files)
        self.addSeparator()
        self.addWidget(self.cb_instances)
        self.addSeparator()

        self.retranslate()

    def set_issue_count(self, count):
        self.__issues = count
        self.filter_issues.setText(interface.text('ToolBar', 'Flagged ({})').format(count))
        button = self.widgetForAction(self.filter_issues)
        button.setMinimumWidth(button.sizeHint().width())        # la scritta non si accorcia quando la finestra e' stretta

    def retranslate(self):
        self.set_issue_count(self.__issues)
        self.filter_issues.setToolTip(interface.text('ToolBar', 'Show only the rows flagged by "{}"').format(
            interface.text('MainWindow', 'Check translations')))
        self.cb_search.retranslate()
        self.filter_validate_0.setToolTip(interface.text('ToolBar', 'Not translated'))
        self.filter_validate_1.setToolTip(interface.text('ToolBar', 'Partial translation'))
        self.filter_validate_2.setToolTip(interface.text('ToolBar', 'Validated translation'))
        self.filter_validate_3.setToolTip(interface.text('ToolBar', 'To validate'))
        self.filter_validate_4.setToolTip(
            interface.text('ToolBar', 'Different strings') + '\n' +
            interface.text('ToolBar', 'Rows whose original has changed since your dictionary, or whose imported '
                                      'translation differs from yours'))

        self.edt_search.setPlaceholderText(interface.text('ToolBar', 'Search...'))
        self.cb_instances.setItemText(0, interface.text('ToolBar', '-- All instances --'))
        self.cb_files.setItemText(0, interface.text('ToolBar', '-- All files --'))


class FixedLineEdit(QCleaningLineEdit):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.adjusted_size = 200

        self.setClearButtonEnabled(True)
        self.setSizePolicy(QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed))
        self.setContentsMargins(0, 0, 0, 0)

    def sizeHint(self):
        return self.minimumSizeHint()

    def minimumSizeHint(self):
        return QSize(self.adjusted_size, 26)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.clear()


class SearchComboBox(QComboBox):
    """Dove si cerca, scritto a parole. All'inizio in tutte e due le colonne."""

    CHOICES = ((SEARCH_IN_BOTH, 'Original and translation'), (SEARCH_IN_SOURCE, 'Original'),
               (SEARCH_IN_DESTINATION, 'Translation'), (SEARCH_IN_ID, 'ID'))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed))
        for mode, _text in self.CHOICES:
            self.addItem('', mode)

    @property
    def mode(self):
        return self.currentData()

    def retranslate(self):
        for index, (_mode, text) in enumerate(self.CHOICES):
            self.setItemText(index, interface.text('ToolBar', text))
        self.setToolTip(interface.text('ToolBar', 'Where to search'))
        self.fit()

    def fit(self):
        """La scelta si legge sempre intera, anche nella finestra piccola."""
        self.setFixedWidth(max(self.fontMetrics().horizontalAdvance(self.itemText(i)) for i in range(self.count())) + 54)

    def showEvent(self, event):
        super().showEvent(event)
        self.fit()                       # il carattere del tema si conosce solo adesso


class InstancesComboBox(QComboBox):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.adjusted_size = 200

        self.setSizePolicy(QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed))
        self.setContentsMargins(0, 0, 0, 0)

        self.addItem('')

    def sizeHint(self):
        return self.minimumSizeHint()

    def minimumSizeHint(self):
        return QSize(self.adjusted_size, 26)


class FilesComboBox(QComboBox):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.adjusted_size = 470

        # si stringe quando la finestra e' stretta, altrimenti i menu a tendina finirebbero nascosti dietro la freccia
        self.setSizePolicy(QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed))
        self.setContentsMargins(0, 0, 0, 0)

        self.addItem('')

    def sizeHint(self):
        return QSize(self.adjusted_size, 26)

    def minimumSizeHint(self):
        return QSize(150, 26)
