# -*- coding: utf-8 -*-

"""Lo script di aggiornamento parte davvero come dal programma: un processo senza console che poi si chiude.

Nel beta test (1.8.0 -> 1.9.0) lo script partiva "staccato": ogni comando apriva una finestra sua, il collegamento
tra i comandi si perdeva e l'attesa non finiva mai.
"""

import os
import shutil
import subprocess
import sys
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROGRAMMA = """
import subprocess, sys
sys.path.insert(0, sys.argv[1])
from engines import updater
vero = subprocess.Popen
def popen(*a, **k):
    p = vero(*a, **k)
    open(sys.argv[4], 'w').write(str(p.pid))
    return p
subprocess.Popen = popen
updater.launch(sys.argv[2], sys.argv[3], cleanup=sys.argv[3])
"""


@pytest.mark.skipif(sys.platform != 'win32', reason='lo script e\' solo per Windows')
def test_lo_script_finisce_anche_se_il_programma_non_ha_console(tmp_path):
    app, new, pid_file = tmp_path / 'app', tmp_path / 'new', tmp_path / 'pid.txt'
    innocuo = os.path.join(os.environ['SystemRoot'], 'System32', 'whoami.exe')
    for cartella, segno in ((app, 'vecchio'), (new, 'nuovo')):
        (cartella / '_internal').mkdir(parents=True)
        (cartella / '_internal' / 'segno.txt').write_text(segno)
        shutil.copy(innocuo, cartella / 'Lingo.exe')
    pythonw = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
    subprocess.run([pythonw, '-c', PROGRAMMA, ROOT, str(app), str(new), str(pid_file)], check=True, timeout=30)
    registro = app / 'logs' / 'update.log'
    try:
        fine = time.time() + 25
        while time.time() < fine:
            if registro.is_file() and 'riuscito' in registro.read_text(encoding='utf-8', errors='ignore'):
                break
            time.sleep(0.5)
        assert 'riuscito' in registro.read_text(encoding='utf-8', errors='ignore')
        assert (app / '_internal' / 'segno.txt').read_text() == 'nuovo'
    finally:
        # se lo script e' ancora in attesa, si chiude insieme ai comandi che ha aperto
        subprocess.run(['taskkill', '/PID', pid_file.read_text(), '/T', '/F'], capture_output=True)


@pytest.mark.skipif(sys.platform != 'win32', reason='opzioni di avvio di Windows')
def test_ollama_parte_con_una_console_nascosta(monkeypatch, tmp_path):
    from engines import ollama_tools
    visti = {}
    monkeypatch.setattr(subprocess, 'Popen', lambda comando, **opzioni: visti.update(opzioni))
    assert ollama_tools.start_server(str(tmp_path / 'ollama.exe'))
    assert visti['creationflags'] & subprocess.CREATE_NO_WINDOW
    assert not visti['creationflags'] & subprocess.DETACHED_PROCESS      # altrimenti chi avvia lui apre finestre
