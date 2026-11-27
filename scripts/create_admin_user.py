# -*- coding: utf-8 -*-
"""Crea o actualiza el usuario administrador de LUDATAM en SQLite."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bcrypt

from backend.admin_db import SessionLocal, User, init_db


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    parser.add_argument("password")
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=args.email).first()
        hashed = bcrypt.hashpw(args.password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        if user:
            user.password_hash = hashed
        else:
            db.add(User(email=args.email, password_hash=hashed))
        db.commit()
        print(f"Usuario administrador configurado: {args.email}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
PY