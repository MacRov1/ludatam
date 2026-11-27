# -*- coding: utf-8 -*-
"""Configura las credenciales locales del panel de administración de LUDATAM."""

from __future__ import annotations

import hashlib
import json
import secrets
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
AUTH_FILE = PROJECT_ROOT / "admin" / "local-auth.json"
ITERATIONS = 240_000


def main() -> int:
    if len(sys.argv) != 3:
        print("Uso: python scripts/set_admin_credentials.py CORREO CONTRASEÑA")
        return 1

    email = sys.argv[1].strip()
    password = sys.argv[2]

    salt = secrets.token_hex(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS
    ).hex()

    config = {
        "usuario": email,
        "salt": salt,
        "password_hash": password_hash,
        "iterations": ITERATIONS,
        "session_secret": secrets.token_hex(32),
    }

    AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
    AUTH_FILE.write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    try:
        AUTH_FILE.chmod(0o600)
    except OSError:
        pass

    print(f"Credenciales locales actualizadas en {AUTH_FILE}")
    print("La contraseña no se guarda en texto plano.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
