# -*- coding: utf-8 -*-
"""Testi dentro i file .ts4script: si leggono e si riscrivono senza mai eseguire né importare lo script."""

from .bytecode import Ts4Error
from .reader import Script, read_script
from .writer import write_script

# Tipo finto delle righe che arrivano da uno script: non è una tabella di testo e non finisce mai in un .package
SCRIPT_TYPE = 0x54533453
