"""Create private Vision artifacts without changing the process umask or existing ACLs."""
import os
from pathlib import Path

MAX_IMAGES = 128
MAX_PAIRS = 1024
MAX_POINTS = 200_000
MAX_PREVIEW_BYTES = 48 * 1024 * 1024


def check_batch(count, pairs=0):
    if count > MAX_IMAGES:
        raise ValueError(f"{count} fotos excedem o limite de {MAX_IMAGES}. Divida o lote.")
    if pairs > MAX_PAIRS:
        raise ValueError(f"Até {pairs} pares excedem o limite de {MAX_PAIRS}. "
                         "Reduza --window ou divida o lote.")


def check_points(count):
    if count > MAX_POINTS:
        raise ValueError(f"Mais de {MAX_POINTS} correspondências. Reduza --window ou divida o lote.")


def check_previews(size):
    if size > MAX_PREVIEW_BYTES:
        raise ValueError("Prévias acima de 48 MiB. Divida o lote e use outra saída.")


def private_dir(path, *, exist_ok=False):
    # Path.mkdir(parents=True) would apply the mode only to the last directory.
    path = Path(path)
    if not path.parent.exists():
        private_dir(path.parent, exist_ok=True)
    path.mkdir(mode=0o700, exist_ok=exist_ok)


def private_file(path, *, binary=False):
    def opener(name, flags):
        return os.open(name, flags, 0o600)

    return open(path, "xb" if binary else "x", encoding=None if binary else "utf8", opener=opener)


def write_private(path, text):
    with private_file(path) as stream:
        stream.write(text)
