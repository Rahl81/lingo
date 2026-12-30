# -*- coding: utf-8 -*-

"""Guardia: ogni frase che il programma mostra tramite interface.text() deve avere la traduzione italiana."""

import ast
import glob
import os
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = ('.venv', 'build', 'dist', 'tests')


def _is_text_call(node) -> bool:
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'text'
            and isinstance(node.func.value, ast.Name) and node.func.value.id == 'interface' and len(node.args) >= 2)


def _own_context(rel: str):
    """Contesto delle frasi scritte come self.t('frase'): vale per i file che definiscono t() come metodo."""
    return {os.path.join('windows', 'ollama_panel.py'): 'OptionsDialog',
            os.path.join('windows', 'mods_check_dialog.py'): 'ModsCheck',
            os.path.join('windows', 'translation_update_dialog.py'): 'TranslationUpdate'}.get(rel)


def phrases_in_code() -> dict:
    """(contesto, frase) -> file. Vale per interface.text('Ctx', 'frase') e per t('frase') con t = lambda s: interface.text('Ctx', s)."""
    used = {}
    for path in glob.glob(os.path.join(ROOT, '**', '*.py'), recursive=True):
        rel = os.path.relpath(path, ROOT)
        if rel.startswith(SKIP):
            continue
        tree = ast.parse(open(path, encoding='utf-8').read())
        for node in ast.walk(tree):
            if _is_text_call(node) and all(isinstance(a, ast.Constant) for a in node.args[:2]):
                used[(node.args[0].value, node.args[1].value)] = rel
            if isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
                if isinstance(node.func, ast.Name) and node.func.id == 'msg':
                    used[('Engines', node.args[0].value)] = rel          # messaggi dei motori: msg('frase')
                elif isinstance(node.func, ast.Name) and node.func.id == '_t' and rel == os.path.join('windows', 'teach_dialog.py'):
                    used[('TeachDialog', node.args[0].value)] = rel
                elif isinstance(node.func, ast.Attribute) and node.func.attr == 'assistant_text':
                    used[('Assistant', node.args[0].value)] = rel
                elif isinstance(node.func, ast.Attribute) and node.func.attr == 't' and _own_context(rel):
                    used[(_own_context(rel), node.args[0].value)] = rel
            if isinstance(node, ast.FunctionDef):
                context = None
                for n in ast.walk(node):
                    if isinstance(n, ast.Assign) and isinstance(n.value, ast.Lambda) and _is_text_call(n.value.body) \
                            and isinstance(n.value.body.args[0], ast.Constant):
                        context = n.value.body.args[0].value
                if context:
                    for n in ast.walk(node):
                        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 't' and n.args \
                                and isinstance(n.args[0], ast.Constant):
                            used[(context, n.args[0].value)] = rel
    return used


def italian() -> dict:
    result = {}
    for context in ET.parse(os.path.join(ROOT, 'prefs', 'interface', 'italian.xml')).getroot().findall('context'):
        for string in context.findall('string'):
            result[(context.get('name'), string.find('source').text)] = string.find('translation').text or ''
    return result


def test_il_controllo_trova_le_frasi():
    assert len(phrases_in_code()) > 200          # se scende, il controllo non vede più il codice


def test_nessuna_frase_senza_traduzione_italiana():
    it = italian()
    missing = sorted(f'{ctx}: {text!r} ({file})' for (ctx, text), file in phrases_in_code().items() if (ctx, text) not in it)
    assert not missing, 'Frasi senza traduzione in italian.xml:\n' + '\n'.join(missing)


def test_nessuna_traduzione_italiana_vuota():
    empty = [f'{ctx}: {text!r}' for (ctx, text), tr in italian().items() if not tr.strip()]
    assert not empty, 'Traduzioni vuote in italian.xml:\n' + '\n'.join(empty)


def test_segnaposto_delle_frasi_coincidono():
    """{} e {0} devono essere uguali nell'originale e nella traduzione, altrimenti format() si rompe."""
    import re
    bad = [f'{ctx}: {src!r}' for (ctx, src), tr in italian().items()
           if src and sorted(re.findall(r'\{[^}]*\}', src)) != sorted(re.findall(r'\{[^}]*\}', tr))]
    assert not bad, 'Segnaposto diversi:\n' + '\n'.join(bad)
