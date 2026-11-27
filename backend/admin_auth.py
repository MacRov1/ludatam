# -*- coding: utf-8 -*-
"""Autenticación local del panel de administración de LUDATAM."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
AUTH_FILE = PROJECT_ROOT / "admin" / "local-auth.json"
COOKIE_NAME = "ludatam_admin_session"
SESSION_MAX_AGE = 8 * 60 * 60


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64url(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def load_auth_config() -> dict[str, Any]:
    if not AUTH_FILE.exists():
        raise RuntimeError(
            f"No existe {AUTH_FILE}. Ejecuta: python scripts/set_admin_credentials.py CORREO CONTRASEÑA"
        )
    config = json.loads(AUTH_FILE.read_text(encoding="utf-8"))
    for key in ("usuario", "salt", "password_hash", "session_secret"):
        if not config.get(key):
            raise RuntimeError(f"Configuración de autenticación incompleta: falta {key}")
    return config


def verify_credentials(email: str, password: str) -> bool:
    config = load_auth_config()
    salt = bytes.fromhex(config["salt"])
    iterations = int(config.get("iterations", 240_000))
    candidate = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    expected = bytes.fromhex(config["password_hash"])
    email_ok = hmac.compare_digest(email.strip(), str(config["usuario"]))
    password_ok = hmac.compare_digest(candidate, expected)
    return email_ok and password_ok


def issue_session(email: str) -> str:
    config = load_auth_config()
    payload = {
        "u": email.strip(),
        "exp": int(time.time()) + SESSION_MAX_AGE,
    }
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    body = _b64url(raw)
    signature = _b64url(
        hmac.new(
            config["session_secret"].encode("utf-8"),
            body.encode("ascii"),
            hashlib.sha256,
        ).digest()
    )
    return f"{body}.{signature}"


def read_session(value: str | None) -> str | None:
    if not value or "." not in value:
        return None
    body, signature = value.rsplit(".", 1)
    config = load_auth_config()
    expected = _b64url(
        hmac.new(
            config["session_secret"].encode("utf-8"),
            body.encode("ascii"),
            hashlib.sha256,
        ).digest()
    )
    if not hmac.compare_digest(signature, expected):
        return None
    try:
        payload = json.loads(_unb64url(body))
        expires = int(payload.get("exp", 0))
        email = payload.get("u")
    except (TypeError, ValueError, KeyError, binascii.Error):
        return None
    if expires <= int(time.time()) or not email:
        return None
    return str(email)
