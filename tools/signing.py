# -*- coding: utf-8 -*-
"""Chiave e firma degli aggiornamenti. Da usare in un terminale: la frase segreta si scrive solo li'.

  .venv\\Scripts\\python tools\\signing.py crea             crea la chiave (una volta sola)
  .venv\\Scripts\\python tools\\signing.py firma [file.zip]  firma lo zip da pubblicare (crea file.zip.sig)

La chiave segreta sta in  %USERPROFILE%\\.rahl81-firma\\chiave_aggiornamenti.pem , cifrata con la frase. Fanne una copia di
riserva (chiavetta): se si perde, i programmi gia' installati non accettano piu' aggiornamenti.
"""

import base64
import getpass
import glob
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
START = os.getcwd()
os.chdir(ROOT)          # il programma cerca prefs/ rispetto alla cartella di lavoro

from cryptography.hazmat.primitives import serialization                                   # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey            # noqa: E402

from engines import signing, updater                                                       # noqa: E402
from utils.constants import APP_EXE_NAME, APP_VERSION                                      # noqa: E402

def key_path(home: Path) -> Path:
    """La chiave sta in .rahl81-firma (un nome che i programmi di disinstallazione non collegano a Lingo).
    Su un PC dove non e' ancora stata spostata si usa quella nel posto di prima, .lingo."""
    new, old = (home / folder / 'chiave_aggiornamenti.pem' for folder in ('.rahl81-firma', '.lingo'))
    return old if old.exists() and not new.exists() else new


KEY_FILE = key_path(Path.home())
PUBLIC_FILE = ROOT / 'engines' / 'update_key.py'
MIN_PHRASE = 12


def create(phrase: str, key_file: Path = KEY_FILE, public_file: Path = PUBLIC_FILE) -> str:
    if key_file.exists():
        raise SystemExit(f'La chiave esiste già ({key_file}): non la sovrascrivo.')
    if len(phrase) < MIN_PHRASE:
        raise SystemExit(f'La frase deve avere almeno {MIN_PHRASE} caratteri.')
    private = Ed25519PrivateKey.generate()
    key_file.parent.mkdir(parents=True, exist_ok=True)
    key_file.write_bytes(private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                               serialization.BestAvailableEncryption(phrase.encode('utf-8'))))
    public = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    text = public_file.read_text(encoding='utf-8')
    start = text.index('PUBLIC_KEY = ')
    public_file.write_text(text[:start] + f"PUBLIC_KEY = '{public}'\n", encoding='utf-8')
    return public


def sign(path: str, phrase: str, version: str = APP_VERSION, key_file: Path = KEY_FILE, public: str = '') -> str:
    try:
        private = serialization.load_pem_private_key(key_file.read_bytes(), phrase.encode('utf-8'))
    except FileNotFoundError:
        raise SystemExit('Manca la chiave: prima usa  signing.py crea')
    except ValueError:
        raise SystemExit('Frase sbagliata (o chiave rovinata).')
    digest = updater.file_sha256(path)
    signature = base64.b64encode(private.sign(signing.message(version, digest))).decode('ascii')
    if not signing.verify(version, digest, signature, public or signing.public_key()):
        raise SystemExit('Questa chiave non è quella scritta nel programma: firma non creata.')
    out = path + '.sig'
    Path(out).write_text(signature + '\n', encoding='ascii')
    return out


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else ''
    if command == 'crea':
        phrase = getpass.getpass('Scegli una frase segreta (almeno 12 caratteri, non si vede mentre scrivi): ')
        if getpass.getpass('Ripetila: ') != phrase:
            raise SystemExit('Le due frasi sono diverse: non ho creato niente.')
        create(phrase)
        print(f'Chiave creata: {KEY_FILE}\nFanne una copia di riserva e non dimenticare la frase.')
    elif command == 'firma':
        files = [os.path.join(START, f) for f in sys.argv[2:3]] or glob.glob(str(ROOT / 'release' / f'{APP_EXE_NAME}-{APP_VERSION}-windows.zip'))
        if not files:
            raise SystemExit('Non trovo lo zip: prima usa tools\\make_release.py')
        out = sign(files[0], getpass.getpass('Frase segreta: '))
        print(f'Firmato: {out}\nNella Release carica sia lo zip sia il file .sig')
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
