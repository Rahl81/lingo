"""Editor delle traduzioni dell'interfaccia: file, controlli, finestra e invio al progetto."""
import os
import shutil

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from engines import translation_file as tf
from singletons.interface import interface
from windows import translation_editor as te


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def cartella(tmp_path, monkeypatch):
    """Copia delle traduzioni vere in una cartella di prova: i test non toccano mai prefs/interface."""
    dest = tmp_path / 'interface'
    shutil.copytree(os.path.join('prefs', 'interface'), dest)
    monkeypatch.setattr(tf, 'INTERFACE_DIR', str(dest))
    return dest


def muto(monkeypatch, risposta=QMessageBox.StandardButton.Yes):
    """Nessuna finestra vera: le domande ricevono una risposta e si ricordano i messaggi."""
    visti = []
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: visti.append(('q', a[2])) or risposta)
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: visti.append(('w', a[2])))
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: visti.append(('i', a[2])))
    return visti


# --- file -----------------------------------------------------------------------------------------------------------

def test_english_xml_ha_tutte_le_frasi_di_tutte_le_lingue():
    """english.xml e' l'elenco che l'editor mostra: se manca una frase, i traduttori non la vedrebbero.
    Dopo aver aggiunto frasi:  python tools/sync_english.py"""
    assert tf.missing_in_master() == []


def test_lettura_e_scrittura_non_cambiano_nulla(tmp_path):
    meta, rows = tf.read_file(os.path.join('prefs', 'interface', 'italian.xml'))
    p = tmp_path / 'it.xml'
    tf.write_file(str(p), meta, rows)
    assert tf.read_file(str(p)) == (meta, rows)
    assert not os.path.exists(str(p) + '.tmp')
    testo = p.read_text(encoding='utf-8')
    assert testo.startswith('<?xml version="1.0" encoding="utf-8"?>\n<ts language="it_IT"')


def test_traduzione_vuota_si_scrive_come_nel_formato_del_programma(tmp_path):
    p = tmp_path / 'x.xml'
    tf.write_file(str(p), tf.Meta('xx_XX', 'Prova', 'Io'), [tf.Row('Ctx', 'Hello & <b>'), tf.Row('Ctx', 'Bye', 'Ciao')])
    testo = p.read_text(encoding='utf-8')
    assert '<translation/>' in testo and '<translation>Ciao</translation>' in testo and 'Hello &amp; &lt;b&gt;' in testo
    assert tf.read_file(str(p))[1][0].source == 'Hello & <b>'


def test_file_non_valido(tmp_path):
    p = tmp_path / 'brutto.xml'
    p.write_text('<altro/>', encoding='utf-8')
    with pytest.raises(ValueError):
        tf.read_file(str(p))
    p.write_text('non e xml', encoding='utf-8')
    with pytest.raises(ValueError):
        tf.read_file(str(p))


def test_le_frasi_nuove_compaiono_da_tradurre(cartella):
    """Una traduzione vecchia (meno frasi) viene allineata all'elenco: le frasi nuove restano vuote."""
    meta, rows = tf.load(str(cartella / 'chinese.xml'))
    done, total = tf.count(rows)
    assert total == len(tf.master_rows()) and 0 < done < total
    assert [(r.context, r.source) for r in rows] == [(r.context, r.source) for r in tf.master_rows()]


def test_codici_e_nomi_dei_file():
    assert tf.valid_code('es_ES') and tf.valid_code('pt_BR') and tf.valid_code('fil_PH')
    assert not any(tf.valid_code(c) for c in ('', 'es', 'ES_es', 'es-ES', 'e_ES', 'spa_ESP', 'es_ES '))
    assert tf.file_name_for('Español (Spanish)', 'es_ES') == 'spanish.xml'
    assert tf.file_name_for('Türkçe', 'tr_TR') == 'turkce.xml'
    assert tf.file_name_for('???', 'xx_XX') == 'xx_xx.xml'


def test_segnaposto_diversi_sono_un_problema():
    assert tf.has_problem(tf.Row('C', 'Found {} files', 'Trovati file'))
    assert tf.has_problem(tf.Row('C', 'Found {} files', 'Trovati {} {} file'))
    assert not tf.has_problem(tf.Row('C', 'Found {} files', 'Trovati {} file'))
    assert not tf.has_problem(tf.Row('C', 'Found {} files', ''))                 # vuota = da tradurre, non un errore


def test_una_lingua_nuova_non_copre_un_file_esistente(cartella):
    p = tf.path_for(tf.Meta('xx_XX', 'Italiano (Italian)'))
    assert os.path.basename(p) == 'italian_2.xml'
    assert tf.path_for(tf.Meta('it_IT', 'Qualunque')) == tf.find_by_code('it_IT')
    assert tf.find_by_code('zz_ZZ') is None


def test_url_e_titolo_di_invio():
    assert tf.upload_url() == 'https://github.com/Rahl81/lingo/upload/main/prefs/interface'
    assert tf.suggested_title(tf.Meta('es_ES', 'Español (Spanish)')) == 'Translation: Español (Spanish) (es_ES)'


# --- finestra ---------------------------------------------------------------------------------------------------------

def test_si_apre_con_la_lingua_in_uso_e_si_modifica(app, cartella, monkeypatch):
    muto(monkeypatch)
    monkeypatch.setattr(type(interface), 'code', property(lambda self: 'zh_TW'))
    e = te.TranslationEditor()
    assert e.edit_code.text() == 'zh_TW' and e.table.rowCount() == len(tf.master_rows())
    done, total = tf.count(e.rows)
    vuota = next(i for i, r in enumerate(e.rows) if not r.translation)
    e.table.item(vuota, te.C_TRANSLATION).setText('Prova')
    assert tf.count(e.rows)[0] == done + 1 and e.dirty
    assert str(done + 1) in e.lbl_stats.text() and str(total) in e.lbl_stats.text()
    assert e.bar.value() == done + 1 and e.bar.maximum() == total
    e.dirty = False


def test_filtri_e_evidenziazione(app, cartella, monkeypatch):
    muto(monkeypatch)
    monkeypatch.setattr(type(interface), 'code', property(lambda self: 'zh_TW'))
    e = te.TranslationEditor()
    e.only_empty.setChecked(True)
    nascoste = [i for i, r in enumerate(e.rows) if e.table.isRowHidden(i)]
    assert nascoste and all(e.rows[i].translation for i in nascoste)
    assert not any(e.table.isRowHidden(i) for i, r in enumerate(e.rows) if not r.translation)
    e.only_empty.setChecked(False)
    e.search.setText('search and edit')
    visibili = [i for i in range(len(e.rows)) if not e.table.isRowHidden(i)]
    assert visibili and all('search and edit' in e.rows[i].source.lower() or 'search and edit' in e.rows[i].translation.lower() for i in visibili)
    e.search.setText('')
    i = next(i for i, r in enumerate(e.rows) if r.source.count('{}') == 1)
    e.table.item(i, te.C_TRANSLATION).setText('senza segnaposto')
    assert e.table.item(i, te.C_TRANSLATION).background() == te.TINT_PROBLEM
    e.dirty = False


def test_salvataggio_crea_il_file_e_lo_rende_noto(app, cartella, monkeypatch):
    visti = muto(monkeypatch)
    e = te.TranslationEditor()
    e.edit_code.setText('es_ES')
    e.edit_name.setText('Español (Spanish)')
    e.edit_authors.setText('Tina')
    e.table.item(0, te.C_TRANSLATION).setText('Buscar y editar')
    chiamate = []
    monkeypatch.setattr(interface, 'refresh', lambda: chiamate.append(1))
    path = e.save()
    assert path and os.path.basename(path) == 'spanish_2.xml' or os.path.basename(path) == 'spanish.xml'
    meta, rows = tf.read_file(path)
    assert meta == tf.Meta('es_ES', 'Español (Spanish)', 'Tina') and rows[0].translation == 'Buscar y editar'
    assert chiamate and not e.dirty and path in e.lbl_status.text()


def test_salvataggio_rifiuta_codice_e_nome_sbagliati(app, cartella, monkeypatch):
    visti = muto(monkeypatch)
    e = te.TranslationEditor()
    e.edit_code.setText('spagnolo')
    assert e.save() is None and visti[-1][0] == 'w'
    e.edit_code.setText('es_ES')
    e.edit_name.setText('')
    assert e.save() is None and len(visti) == 2
    e.dirty = False


def test_nuova_lingua_parte_vuota_e_una_gia_esistente_si_apre(app, cartella, monkeypatch):
    visti = muto(monkeypatch)
    e = te.TranslationEditor()
    risposte = [tf.Meta('fr_CA', 'Français (Canadian French)', 'Io')]
    monkeypatch.setattr(te.NewLanguageDialog, 'exec', lambda self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(te.NewLanguageDialog, 'meta', lambda self: risposte[0])
    e.new_language()
    assert e.edit_code.text() == 'fr_CA' and tf.count(e.rows)[0] == 0 and e.path is None and e.dirty
    e.dirty = False
    risposte[0] = tf.Meta('it_IT', 'Altro nome')
    e.new_language()
    assert e.path == tf.find_by_code('it_IT') and e.edit_name.text() == 'Italiano (Italian)' and visti[-1][0] == 'i'


def test_chiudere_con_modifiche_chiede_cosa_fare(app, cartella, monkeypatch):
    muto(monkeypatch, QMessageBox.StandardButton.Cancel)
    e = te.TranslationEditor()
    e.table.item(0, te.C_TRANSLATION).setText('cambiata')
    e.show()
    assert not e.close() and e.isVisible()                       # Annulla: resta aperta
    muto(monkeypatch, QMessageBox.StandardButton.Discard)
    assert e.close() and not e.isVisible()                       # Scarta: si chiude senza salvare


def test_invio_al_progetto_salva_copia_il_titolo_e_apre_github(app, cartella, monkeypatch):
    muto(monkeypatch)
    aperti, mostrati = [], []
    monkeypatch.setattr(te.QDesktopServices, 'openUrl', lambda url: aperti.append(url.toString()) or True)
    monkeypatch.setattr(te.TranslationEditor, 'reveal', staticmethod(lambda p: mostrati.append(p)))
    e = te.TranslationEditor()
    e.edit_code.setText('es_ES')
    e.edit_name.setText('Español (Spanish)')
    e.table.item(0, te.C_TRANSLATION).setText('Buscar y editar')
    e.send()
    assert aperti == [tf.upload_url()]
    assert QApplication.clipboard().text() == 'Translation: Español (Spanish) (es_ES)'
    assert len(mostrati) == 1 and os.path.exists(mostrati[0]) and tf.read_file(mostrati[0])[1][0].translation == 'Buscar y editar'


def test_invio_annullato_o_senza_traduzioni_non_apre_nulla(app, cartella, monkeypatch):
    aperti = []
    monkeypatch.setattr(te.QDesktopServices, 'openUrl', lambda url: aperti.append(url) or True)
    monkeypatch.setattr(te.TranslationEditor, 'reveal', staticmethod(lambda p: aperti.append(p)))
    visti = muto(monkeypatch, QMessageBox.StandardButton.No)
    e = te.TranslationEditor()
    e.set_content(tf.Meta('tr_TR', 'Türkçe'), tf.master_rows(), None)
    e.send()
    assert not aperti and visti[-1][0] == 'i'                    # niente di tradotto: avvisa e basta
    e.table.item(0, te.C_TRANSLATION).setText('Merhaba')
    e.send()
    assert not aperti                                              # ha risposto No: non salva ne' apre
    assert not os.path.exists(os.path.join(str(cartella), 'turkce.xml'))
    e.dirty = False


def test_invio_con_segnaposto_sbagliati_chiede_conferma(app, cartella, monkeypatch):
    visti = muto(monkeypatch, QMessageBox.StandardButton.No)
    e = te.TranslationEditor()
    e.set_content(tf.Meta('es_ES', 'Español (Spanish)'), [tf.Row('C', 'Found {} files', 'Encontrados')], None)
    e.send()
    assert len(visti) == 1 and 'red' in visti[0][1]


def test_le_opzioni_aprono_l_editor_e_rifanno_l_elenco_lingue(app, cartella, monkeypatch):
    from windows.options_dialog import OptionsDialog
    aperto = []
    monkeypatch.setattr(te.TranslationEditor, '__init__', lambda self, parent=None: QDialog.__init__(self, parent))
    monkeypatch.setattr(te.TranslationEditor, 'exec', lambda self: aperto.append(1) or 0)
    d = OptionsDialog(None)
    assert d.btn_translation.text()
    prima = d.cb_language.count()
    d.btn_translation.click()
    assert aperto and d.cb_language.count() == prima
    d.close()
