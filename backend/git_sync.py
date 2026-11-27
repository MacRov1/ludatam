# -*- coding: utf-8 -*-
"""Sincronizacion de contenidos mediante Git y Git Credential Manager."""

from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ADMIN_CONFIG = PROJECT_ROOT / "admin" / "config.yml"


def _run(args: list[str]) -> tuple[bool, str]:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    output = (result.stdout or "") + (result.stderr or "")
    return result.returncode == 0, output.strip()


def git_available() -> bool:
    ok, _ = _run(["--version"])
    return ok


def _collection_folder(collection: str) -> str | None:
    if not ADMIN_CONFIG.exists():
        return None
    cfg = yaml.safe_load(ADMIN_CONFIG.read_text(encoding="utf-8")) or {}
    for c in cfg.get("collections", []):
        if c.get("name") == collection:
            return c.get("folder")
    return None


def sync_paths(paths: list[str], message: str, delete: bool = False) -> tuple[bool, str | None]:
    if not paths:
        return True, None
    if delete:
        for p in paths:
            _run(["rm", "--cached", "--ignore-unmatch", p])
            full = PROJECT_ROOT / p
            if full.exists():
                try:
                    full.unlink()
                except OSError:
                    pass
        ok, out = _run(["add", "-A", *paths])
        if not ok:
            # fallback
            ok, out = _run(["add", "-u"])
    else:
        ok, out = _run(["add", *paths])
        if not ok:
            return False, f"git add fallo: {out}"
    # check staged changes
    ok, out = _run(["diff", "--cached", "--quiet"])
    if ok:
        return True, None
    ok, out = _run(["commit", "-m", message])
    if not ok:
        return False, f"git commit fallo: {out}"
    ok, out = _run(["push", "origin", "main"])
    if not ok:
        return False, f"git push fallo: {out}"
    return True, None


def sync_record(collection: str, record_id: str, action: str, extra_paths: list[str] | None = None) -> tuple[bool, str | None]:
    folder = _collection_folder(collection)
    paths = []
    if folder:
        paths.append(f"{folder}/{record_id}.md")
    if extra_paths:
        paths.extend(extra_paths)
    message = f"Actualizar {collection}/{record_id} ({action})"
    return sync_paths(paths, message, delete=(action == "delete"))
