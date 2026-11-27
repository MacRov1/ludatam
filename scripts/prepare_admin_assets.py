# -*- coding: utf-8 -*-
"""Copia el bundle local de Decap CMS dentro de docs/admin/dist.

El panel se sirve junto con el sitio de MkDocs, sin CDN ni hosting externo.
Se copian únicamente la entrada `decap-cms.js`, sus fragmentos
`*.decap-cms.js` y la hoja `cms.css`; se excluyen los mapas de depuración
y la variante duplicada `*.cms.js`.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SOURCE = BASE / "node_modules" / "decap-cms" / "dist"
TARGET = BASE / "docs" / "admin" / "dist"


def main() -> int:
    if not SOURCE.is_dir():
        print(f"ERROR: no existe {SOURCE}. Ejecutar 'npm install decap-cms' primero.")
        return 1

    if TARGET.exists():
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)

    copied = 0
    total = 0
    for path in sorted(SOURCE.iterdir()):
        if not path.is_file():
            continue
        name = path.name
        wanted = name == "decap-cms.js" or name == "cms.css" or name.endswith(".decap-cms.js")
        if not wanted or name.endswith(".map"):
            continue
        destination = TARGET / name
        shutil.copy2(path, destination)
        copied += 1
        total += destination.stat().st_size

    print(f"Decap CMS local: {copied} archivos copiados en {TARGET}")
    print(f"Tamaño total: {total / (1024 * 1024):.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
