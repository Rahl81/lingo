# -*- coding: utf-8 -*-
"""Lettore dei .pyc di Python 3.7 (quello del gioco): legge la struttura "marshal" byte per byte, non esegue niente."""

import struct

MAGIC_37 = b'\x42\x0d\x0d\x0a'
HEADER = 16
MAX_DEPTH = 100


class Ts4Error(Exception):
    """Script illeggibile o di una versione non supportata."""


class Code:
    __slots__ = ('argcount', 'kwonly', 'nlocals', 'stacksize', 'flags', 'code', 'consts', 'names', 'varnames',
                 'freevars', 'cellvars', 'filename', 'name', 'firstline', 'lnotab')


def parse(data: bytes, hook=None):
    """L'oggetto contenuto in `data` (senza l'intestazione del .pyc).

    `hook(inizio, fine, tipo, bandiera, testo)` è chiamata per ogni testo scritto per esteso nel file."""
    pos = 0
    refs = []

    def take(n):
        nonlocal pos
        if n < 0 or pos + n > len(data):
            raise Ts4Error('dati troncati')
        part = data[pos:pos + n]
        pos += n
        return part

    def i32():
        return struct.unpack('<i', take(4))[0]

    def obj(depth=0):
        if depth > MAX_DEPTH:
            raise Ts4Error('struttura troppo annidata')
        start = pos
        byte = take(1)[0]
        kind, flag = chr(byte & 0x7F), byte & 0x80
        slot = None
        if flag:
            slot = len(refs)
            refs.append(None)
        if kind in 'NTFS.':
            value = {'N': None, 'T': True, 'F': False, 'S': StopIteration, '.': Ellipsis}[kind]
        elif kind == 'i':
            value = i32()
        elif kind == 'g':
            value = struct.unpack('<d', take(8))[0]
        elif kind == 'y':
            value = complex(*struct.unpack('<dd', take(16)))
        elif kind == 'l':
            n = i32()
            value = sum(struct.unpack('<H', take(2))[0] << (15 * k) for k in range(abs(n)))
            value = -value if n < 0 else value
        elif kind == 's':
            value = take(i32())
        elif kind in 'utaA':
            value = take(i32()).decode('utf-8', 'surrogatepass')
        elif kind in 'zZ':
            value = take(take(1)[0]).decode('latin-1')
        elif kind in ')([<>':
            n = take(1)[0] if kind == ')' else i32()
            if n < 0 or n > len(data):
                raise Ts4Error('lunghezza impossibile')
            value = tuple(obj(depth + 1) for _ in range(n))
        elif kind == '{':
            value = {}
            while data[pos:pos + 1] != b'0':
                key = obj(depth + 1)
                value[key] = obj(depth + 1)
            take(1)
        elif kind == 'r':
            index = i32()
            if not 0 <= index < len(refs):
                raise Ts4Error('riferimento impossibile')
            value = refs[index]
        elif kind == 'c':
            value = Code()
            if flag:
                refs[slot] = value
            value.argcount, value.kwonly, value.nlocals, value.stacksize, value.flags = (i32() for _ in range(5))
            for field in ('code', 'consts', 'names', 'varnames', 'freevars', 'cellvars', 'filename', 'name'):
                setattr(value, field, obj(depth + 1))
            value.firstline = i32()
            value.lnotab = obj(depth + 1)
        else:
            raise Ts4Error('tipo di dato sconosciuto')
        if flag:
            refs[slot] = value
        if hook and kind in 'utaAzZ':
            hook(start, pos, kind, flag, value)
        return value

    root = obj()
    if pos != len(data):
        raise Ts4Error('dati in più in fondo al file')
    return root


def load_pyc(raw: bytes, hook=None):
    if raw[:4] != MAGIC_37:
        raise Ts4Error('versione di Python non supportata')
    try:
        return parse(raw[HEADER:], hook)
    except Ts4Error:
        raise
    except Exception as exc:
        raise Ts4Error(str(exc))


def codes(root):
    """Il blocco di codice e tutti quelli che contiene."""
    if not isinstance(root, Code):
        raise Ts4Error('il file non contiene codice')
    stack = [root]
    while stack:
        item = stack.pop()
        if isinstance(item, Code):
            yield item
            stack.extend(item.consts)
        elif isinstance(item, tuple):
            stack.extend(item)
