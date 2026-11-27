# -*- coding: utf-8 -*-
"""Administrador propio de LUDATAM (FastAPI + SQLite/PostgreSQL)."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import bcrypt
import yaml
from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .git_sync import sync_paths, sync_record as git_sync_record
from .admin_db import (
    ContentRecord,
    LoginAttempt,
    SyncOperation,
    User,
    get_db,
    init_db,
    json_dumps,
    json_loads,
    SessionLocal,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ADMIN_CONFIG = PROJECT_ROOT / "admin" / "config.yml"
CONTENT_DIR = PROJECT_ROOT / "content"
SITE_DIR = PROJECT_ROOT / "site"
ADMIN_UI_DIR = PROJECT_ROOT / "docs" / "admin"

IS_PRODUCTION = os.environ.get("LUDATAM_ENV", "development").strip().lower() == "production"
SESSION_SECRET = os.environ.get("LUDATAM_SESSION_SECRET")
if IS_PRODUCTION and not SESSION_SECRET:
    raise RuntimeError("LUDATAM_SESSION_SECRET es obligatorio en producción")
SESSION_SECRET = SESSION_SECRET or "dev-secret-change-me"
COOKIE_NAME = "ludatam_admin_session"
CSRF_COOKIE = "ludatam_csrf"
SESSION_MAX_AGE = 8 * 60 * 60
RATE_LIMIT = 5
RATE_WINDOW = 300

ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("LUDATAM_ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",") if o.strip()]


def load_collection_schemas() -> dict[str, dict]:
    if not ADMIN_CONFIG.exists():
        return {}
    config = yaml.safe_load(ADMIN_CONFIG.read_text(encoding="utf-8")) or {}
    schemas = {}
    for collection in config.get("collections", []):
        name = collection.get("name")
        if not name:
            continue
        schemas[name] = {
            "name": name,
            "label": collection.get("label", name),
            "folder": collection.get("folder"),
            "id_field": collection.get("identifier_field"),
            "create": bool(collection.get("create", True)),
            "slug": collection.get("slug"),
            "extension": collection.get("extension", "md"),
            "format": collection.get("format", "frontmatter"),
            "fields": collection.get("fields", []),
        }
    return schemas


SCHEMAS = load_collection_schemas()


def collection_folder(collection: str) -> Path:
    schema = SCHEMAS.get(collection)
    if not schema or not schema.get("folder"):
        raise HTTPException(status_code=404, detail="Coleccion no encontrada")
    return PROJECT_ROOT / schema["folder"]


def collection_id_field(collection: str) -> str:
    schema = SCHEMAS.get(collection)
    if not schema or not schema.get("id_field"):
        raise HTTPException(status_code=404, detail="Coleccion sin identificador")
    return schema["id_field"]


def record_exists(collection: str, record_id: str) -> bool:
    db = SessionLocal()
    try:
        return db.query(ContentRecord).filter_by(collection=collection, record_id=record_id).first() is not None
    finally:
        db.close()


def get_record(collection: str, record_id: str) -> ContentRecord | None:
    db = SessionLocal()
    try:
        return db.query(ContentRecord).filter_by(collection=collection, record_id=record_id).first()
    finally:
        db.close()


def validate_record(collection: str, data: dict) -> None:
    schema = SCHEMAS.get(collection)
    if not schema:
        raise HTTPException(status_code=404, detail="Coleccion no encontrada")
    for field in schema["fields"]:
        name = field.get("name")
        if field.get("required") and not str(data.get(name) or "").strip():
            raise HTTPException(status_code=422, detail=f"Falta el campo obligatorio: {name}")
        pattern = field.get("pattern")
        if pattern and isinstance(pattern, list) and len(pattern) >= 1 and data.get(name):
            try:
                if not re.fullmatch(str(pattern[0]), str(data.get(name))):
                    hint = pattern[1] if len(pattern) > 1 else pattern[0]
                    raise HTTPException(status_code=422, detail=f"El campo {name} no cumple el formato requerido ({hint})")
            except re.error:
                pass
        if field.get("widget") == "relation":
            target = field.get("collection")
            value = data.get(name)
            if value:
                values = value if isinstance(value, list) else [value]
                for item in values:
                    if not record_exists(target, str(item)):
                        raise HTTPException(status_code=422, detail=f"Relacion inexistente en {target}: {item}")


def issue_session(email: str, session_version: int = 0) -> str:
    import base64
    import hmac
    import json
    import time

    payload = {"u": email, "exp": int(time.time()) + SESSION_MAX_AGE, "sv": session_version}
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    sig = base64.urlsafe_b64encode(hmac.new(SESSION_SECRET.encode(), body.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
    return f"{body}.{sig}"


def read_session(value: str | None) -> str | None:
    if not value or "." not in value:
        return None
    import base64
    import hmac
    import json
    import time

    body, sig = value.rsplit(".", 1)
    expected = base64.urlsafe_b64encode(hmac.new(SESSION_SECRET.encode(), body.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except Exception:  # noqa: BLE001
        return None
    if int(payload.get("exp", 0)) <= int(time.time()):
        return None
    return payload.get("u")


def issue_csrf() -> str:
    return os.urandom(24).hex()


def write_markdown(collection: str, record_id: str, data: dict, body: str) -> None:
    import yaml

    folder = collection_folder(collection)
    folder.mkdir(parents=True, exist_ok=True)
    id_field = collection_id_field(collection)
    front = dict(data)
    front[id_field] = record_id
    for key in ("_id", "_collection", "_body"):
        front.pop(key, None)
    text = "---\n" + yaml.safe_dump(front, sort_keys=False, allow_unicode=True).strip() + "\n---\n"
    if body:
        text += "\n" + body.strip() + "\n"
    (folder / f"{record_id}.md").write_text(text, encoding="utf-8")


def delete_markdown(collection: str, record_id: str) -> None:
    folder = collection_folder(collection)
    path = folder / f"{record_id}.md"
    if path.exists():
        path.unlink()


def sync_to_github(collection: str, record_id: str, action: str, data: dict, body: str) -> tuple[bool, str | None, str | None]:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return False, None, "GITHUB_TOKEN no configurado"
    owner = "MacRov1"
    repo = "ludatam"
    branch = "main"
    folder = SCHEMAS[collection]["folder"]
    path = f"{folder}/{record_id}.md"
    api_base = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    # Obtener SHA actual si existe.
    remote_sha = None
    try:
        req = urllib.request.Request(f"{api_base}?ref={branch}", headers=headers, method="GET")
        with urllib.request.urlopen(req, timeout=15) as resp:
            info = json.loads(resp.read().decode("utf-8"))
            remote_sha = info.get("sha")
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            return False, None, f"Error consultando GitHub: {exc.code}"

    if action == "delete":
        if not remote_sha:
            return True, None, None
        payload = {"message": f"Eliminar {collection}/{record_id}", "sha": remote_sha, "branch": branch}
        req = urllib.request.Request(api_base, data=json.dumps(payload).encode(), headers={**headers, "Content-Type": "application/json"}, method="DELETE")
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                info = json.loads(resp.read().decode("utf-8"))
                return True, info.get("content", {}).get("sha"), None
        except urllib.error.HTTPError as exc:
            return False, None, f"Error eliminando en GitHub: {exc.code}"

    # create or update
    import yaml

    front = dict(data)
    front[SCHEMAS[collection]["id_field"]] = record_id
    for key in ("_id", "_collection", "_body"):
        front.pop(key, None)
    text = "---\n" + yaml.safe_dump(front, sort_keys=False, allow_unicode=True).strip() + "\n---\n"
    if body:
        text += "\n" + body.strip() + "\n"
    content_b64 = __import__("base64").b64encode(text.encode("utf-8")).decode("ascii")
    payload = {
        "message": f"Actualizar {collection}/{record_id}",
        "content": content_b64,
        "branch": branch,
    }
    if remote_sha:
        payload["sha"] = remote_sha
    req = urllib.request.Request(api_base, data=json.dumps(payload).encode(), headers={**headers, "Content-Type": "application/json"}, method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            info = json.loads(resp.read().decode("utf-8"))
            return True, info.get("content", {}).get("sha"), None
    except urllib.error.HTTPError as exc:
        return False, None, f"Error guardando en GitHub: {exc.code}"


def enqueue_sync(db: Session, collection: str, record_id: str, action: str) -> SyncOperation:
    op = SyncOperation(collection=collection, record_id=record_id, action=action, status="pending")
    db.add(op)
    db.commit()
    db.refresh(op)
    return op


def process_sync_operation(op_id: int) -> None:
    db = SessionLocal()
    try:
        op = db.query(SyncOperation).filter_by(id=op_id).first()
        if not op or op.status not in ("pending", "failed"):
            return
        record = db.query(ContentRecord).filter_by(collection=op.collection, record_id=op.record_id).first()
        if op.action == "delete":
            data, body = {}, ""
        elif record:
            data = json_loads(record.data)
            body = record.body or ""
        else:
            op.status = "failed"
            op.last_error = "Registro no encontrado"
            op.updated_at = datetime.utcnow()
            db.commit()
            return {"ok": False, "status": "failed", "error": op.last_error}
        op.attempts += 1
        # Sincronizar imagenes referenciadas
        extra_paths = []
        for value in (data or {}).values():
            if isinstance(value, str) and value.startswith("/assets/images/"):
                rel = "docs" + value
                extra_paths.append(rel)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, str) and item.startswith("/assets/images/"):
                        extra_paths.append("docs" + item)
        ok, error = git_sync_record(op.collection, op.record_id, op.action, extra_paths=extra_paths)
        if ok:
            op.status = "synced"
            op.remote_sha = None
            op.last_error = None
        else:
            op.status = "failed"
            op.last_error = error
        op.updated_at = datetime.utcnow()
        db.commit()
        return {"ok": op.status == "synced", "status": op.status, "error": op.last_error}
    finally:
        db.close()


def retry_pending_syncs() -> None:
    db = SessionLocal()
    try:
        ops = db.query(SyncOperation).filter(SyncOperation.status.in_(["pending", "failed"])).all()
        ids = [op.id for op in ops]
    finally:
        db.close()
    for op_id in ids:
        process_sync_operation(op_id)



def read_session_version(value: str | None) -> int | None:
    if not value or "." not in value:
        return None
    import base64
    import hmac
    import json

    body, sig = value.rsplit(".", 1)
    secret = SESSION_SECRET
    expected = base64.urlsafe_b64encode(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except Exception:  # noqa: BLE001
        return None
    return int(payload.get("sv", 0))


class LoginIn(BaseModel):
    email: str
    password: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


class RecordIn(BaseModel):
    data: dict[str, Any]
    body: str = ""


if IS_PRODUCTION and ("*" in ALLOWED_ORIGINS or not ALLOWED_ORIGINS):
    raise RuntimeError("LUDATAM_ALLOWED_ORIGINS debe definir origenes explicitos en produccion")

app = FastAPI(title="LUDATAM Admin", docs_url=None, redoc_url=None, openapi_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def csrf_protect(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
        if request.url.path not in ("/api/auth/login",):
            csrf_cookie = request.cookies.get(CSRF_COOKIE)
            csrf_header = request.headers.get("X-CSRF-Token")
            if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
                return JSONResponse({"detail": "Token CSRF inválido"}, status_code=403)
    return await call_next(request)



def create_user(email: str, password: str, overwrite: bool = False) -> None:
    init_db()
    db = SessionLocal()
    try:
        existing = db.query(User).filter_by(email=email).first()
        if existing and not overwrite:
            return
        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        if existing:
            existing.password_hash = hashed
            existing.must_change_password = False
        else:
            db.add(User(email=email, password_hash=hashed, must_change_password=False))
        db.commit()
    finally:
        db.close()


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    if IS_PRODUCTION:
        seed_email = os.environ.get("LUDATAM_ADMIN_EMAIL")
        seed_password = os.environ.get("LUDATAM_ADMIN_PASSWORD")
    else:
        seed_email = os.environ.get("LUDATAM_ADMIN_EMAIL", "prueba@gmail.com")
        seed_password = os.environ.get("LUDATAM_ADMIN_PASSWORD", "12345678")
    if seed_email and seed_password:
        create_user(seed_email, seed_password, overwrite=False)
    threading.Thread(target=retry_pending_syncs, daemon=True).start()


def current_user(request: Request) -> str:
    email = read_session(request.cookies.get(COOKIE_NAME))
    if not email:
        raise HTTPException(status_code=401, detail="Sesion no iniciada")
    token_sv = read_session_version(request.cookies.get(COOKIE_NAME))
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        if not user or int(user.session_version or 0) != int(token_sv or 0):
            raise HTTPException(status_code=401, detail="Sesion no iniciada")
    finally:
        db.close()
    return email


def require_writable(email: str = Depends(current_user)) -> str:
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        if user and bool(user.must_change_password):
            raise HTTPException(status_code=403, detail="Debe cambiar la contraseña antes de continuar")
    finally:
        db.close()
    return email


def rate_limit_check(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    db = SessionLocal()
    try:
        cutoff = datetime.utcnow() - timedelta(seconds=RATE_WINDOW)
        count = db.query(LoginAttempt).filter(LoginAttempt.ip_address == ip, LoginAttempt.created_at >= cutoff).count()
        if count >= RATE_LIMIT:
            raise HTTPException(status_code=429, detail="Demasiados intentos. Espera unos minutos.")
    finally:
        db.close()


@app.get("/api/health")
def health() -> dict:
    db_ok = False
    try:
        db = SessionLocal()
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        db.close()
        db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
    return {
        "status": "ok" if db_ok else "error",
        "database": db_ok,
        "sync_pending": SessionLocal().query(SyncOperation).filter(SyncOperation.status.in_(["pending", "failed"])).count(),
        "github_configured": bool(os.environ.get("GITHUB_TOKEN")),
    }


@app.post("/api/auth/login")
def login(payload: LoginIn, request: Request, response: Response) -> dict:
    rate_limit_check(request)
    ip = request.client.host if request.client else "unknown"
    db = SessionLocal()
    db.add(LoginAttempt(ip_address=ip))
    db.commit()
    db.close()
    if not verify_password(payload.email, payload.password):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")
    # Limpiar intentos tras login exitoso.
    db = SessionLocal()
    db.query(LoginAttempt).filter_by(ip_address=ip).delete()
    db.commit()
    db.close()
    db = SessionLocal()
    user = db.query(User).filter_by(email=payload.email).first()
    must_change = bool(user.must_change_password) if user else False
    version = int(user.session_version or 0) if user else 0
    db.close()
    csrf = issue_csrf()
    response.set_cookie(COOKIE_NAME, issue_session(payload.email, version), max_age=SESSION_MAX_AGE, httponly=True, samesite="lax", path="/", secure=IS_PRODUCTION)
    response.set_cookie(CSRF_COOKIE, csrf, max_age=SESSION_MAX_AGE, httponly=False, samesite="lax", path="/", secure=IS_PRODUCTION)
    return {"ok": True, "email": payload.email, "must_change_password": must_change}


@app.post("/api/auth/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def me(email: str = Depends(current_user)) -> dict:
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        must_change = bool(user.must_change_password) if user else False
    finally:
        db.close()
    return {"authenticated": True, "email": email, "must_change_password": must_change}


@app.post("/api/auth/change-password")
def change_password(payload: ChangePasswordIn, email: str = Depends(current_user)) -> dict:
    if len(payload.new_password) < 8:
        raise HTTPException(status_code=422, detail="La contraseña debe tener al menos 8 caracteres")
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        if not user:
            raise HTTPException(status_code=404, detail="Usuario no encontrado")
        if not bcrypt.checkpw(payload.current_password.encode("utf-8"), user.password_hash.encode("utf-8")):
            raise HTTPException(status_code=401, detail="Contraseña actual incorrecta")
        user.password_hash = bcrypt.hashpw(payload.new_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        user.must_change_password = False
        user.session_version = int(user.session_version or 0) + 1
        db.commit()
    finally:
        db.close()
    return {"ok": True}


def verify_password(email: str, password: str) -> bool:
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        if not user:
            return False
        return bcrypt.checkpw(password.encode("utf-8"), user.password_hash.encode("utf-8"))
    finally:
        db.close()


@app.get("/api/schema")
def schema() -> dict:
    return {"collections": list(SCHEMAS.values())}


@app.get("/api/collections/{collection}")
def list_records(collection: str, email: str = Depends(current_user)) -> dict:
    if collection not in SCHEMAS:
        raise HTTPException(status_code=404, detail="Coleccion no encontrada")
    db = SessionLocal()
    try:
        records = db.query(ContentRecord).filter_by(collection=collection).order_by(ContentRecord.record_id).all()
        items = []
        for r in records:
            data = json_loads(r.data)
            id_field = SCHEMAS[collection]["id_field"]
            title = data.get("title") or data.get("name") or r.record_id
            items.append({"id": r.record_id, "title": title, "data": data, "body": r.body or ""})
        return {"collection": collection, "items": items, "count": len(items)}
    finally:
        db.close()


@app.get("/api/collections/{collection}/options")
def collection_options(collection: str, email: str = Depends(current_user)) -> dict:
    if collection not in SCHEMAS:
        raise HTTPException(status_code=404, detail="Coleccion no encontrada")
    db = SessionLocal()
    try:
        records = db.query(ContentRecord).filter_by(collection=collection).order_by(ContentRecord.record_id).all()
        options = []
        for r in records:
            data = json_loads(r.data)
            label = data.get("title") or data.get("name") or r.record_id
            options.append({"value": r.record_id, "label": str(label)})
        return {"collection": collection, "options": options}
    finally:
        db.close()


@app.get("/api/collections/{collection}/{record_id}")
def get_record_endpoint(collection: str, record_id: str, email: str = Depends(current_user)) -> dict:
    db = SessionLocal()
    try:
        record = db.query(ContentRecord).filter_by(collection=collection, record_id=record_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="Registro no encontrado")
        data = json_loads(record.data)
        data["_id"] = record.record_id
        data["_collection"] = record.collection
        data["_body"] = record.body or ""
        return data
    finally:
        db.close()


@app.post("/api/collections/{collection}")
def create_record(collection: str, payload: RecordIn, email: str = Depends(require_writable)) -> dict:
    if collection not in SCHEMAS:
        raise HTTPException(status_code=404, detail="Coleccion no encontrada")
    id_field = collection_id_field(collection)
    record_id = str(payload.data.get(id_field) or "").strip()
    if not record_id:
        raise HTTPException(status_code=422, detail=f"Falta el campo obligatorio: {id_field}")
    if get_record(collection, record_id):
        raise HTTPException(status_code=409, detail="Ya existe un registro con ese identificador")
    validate_record(collection, payload.data)
    db = SessionLocal()
    try:
        record = ContentRecord(collection=collection, record_id=record_id, data=json_dumps(payload.data), body=payload.body or "")
        db.add(record)
        op = SyncOperation(collection=collection, record_id=record_id, action="create", status="pending")
        db.add(op)
        db.commit()
        db.refresh(op)
        op_id = op.id
    except Exception:  # noqa: BLE001
        db.rollback()
        raise
    finally:
        db.close()
    try:
        write_markdown(collection, record_id, payload.data, payload.body or "")
    except Exception as exc:  # noqa: BLE001
        # Revertir DB si falla escritura
        db = SessionLocal()
        try:
            r = db.query(ContentRecord).filter_by(collection=collection, record_id=record_id).first()
            if r:
                db.delete(r)
            o = db.query(SyncOperation).filter_by(id=op_id).first()
            if o:
                db.delete(o)
            db.commit()
        finally:
            db.close()
        raise HTTPException(status_code=500, detail=f"Error escribiendo Markdown: {exc}")
    sync_result = process_sync_operation(op_id)
    return {"ok": True, "id": record_id, "sync": sync_result}


@app.put("/api/collections/{collection}/{record_id}")
def update_record(collection: str, record_id: str, payload: RecordIn, email: str = Depends(require_writable)) -> dict:
    if collection not in SCHEMAS:
        raise HTTPException(status_code=404, detail="Coleccion no encontrada")
    existing = get_record(collection, record_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Registro no encontrado")
    id_field = collection_id_field(collection)
    new_id = str(payload.data.get(id_field) or record_id).strip()
    if new_id != record_id and get_record(collection, new_id):
        raise HTTPException(status_code=409, detail="Ya existe un registro con ese identificador")
    validate_record(collection, payload.data)
    db = SessionLocal()
    try:
        existing.record_id = new_id
        existing.data = json_dumps(payload.data)
        existing.body = payload.body or ""
        existing.updated_at = datetime.utcnow()
        db.merge(existing)
        op = SyncOperation(collection=collection, record_id=new_id, action="update", status="pending")
        db.add(op)
        db.commit()
        db.refresh(op)
        op_id = op.id
    except Exception:  # noqa: BLE001
        db.rollback()
        raise
    finally:
        db.close()
    if new_id != record_id:
        delete_markdown(collection, record_id)
    try:
        write_markdown(collection, new_id, payload.data, payload.body or "")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error escribiendo Markdown: {exc}")
    sync_result = process_sync_operation(op_id)
    return {"ok": True, "id": new_id, "sync": sync_result}


@app.delete("/api/collections/{collection}/{record_id}")
def delete_record(collection: str, record_id: str, email: str = Depends(require_writable)) -> dict:
    record = get_record(collection, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Registro no encontrado")
    db = SessionLocal()
    try:
        db.delete(record)
        op = SyncOperation(collection=collection, record_id=record_id, action="delete", status="pending")
        db.add(op)
        db.commit()
        db.refresh(op)
        op_id = op.id
    except Exception:  # noqa: BLE001
        db.rollback()
        raise
    finally:
        db.close()
    delete_markdown(collection, record_id)
    sync_result = process_sync_operation(op_id)
    return {"ok": True, "id": record_id, "sync": sync_result}


@app.get("/api/sync/status")
def sync_status(email: str = Depends(current_user)) -> dict:
    db = SessionLocal()
    try:
        pending = db.query(SyncOperation).filter(SyncOperation.status.in_(["pending", "failed"])).count()
        synced = db.query(SyncOperation).filter_by(status="synced").count()
        failed = db.query(SyncOperation).filter_by(status="failed").all()
        return {
            "pending": pending,
            "synced": synced,
            "failed": [{"id": o.id, "collection": o.collection, "record_id": o.record_id, "error": o.last_error} for o in failed],
        }
    finally:
        db.close()


@app.post("/api/sync/retry")
def sync_retry(email: str = Depends(require_writable)) -> dict:
    retry_pending_syncs()
    return {"ok": True}


@app.post("/api/media/upload")
def upload_media(file: UploadFile = File(...), email: str = Depends(require_writable)) -> dict:
    import shutil

    if not file.filename:
        raise HTTPException(status_code=422, detail="Archivo invalido")
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", file.filename)
    target_dir = PROJECT_ROOT / "docs" / "assets" / "images"
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / safe_name
    if target_path.exists():
        stem = target_path.stem
        suffix = target_path.suffix
        counter = 1
        while target_path.exists():
            target_path = target_dir / f"{stem}-{counter}{suffix}"
            counter += 1
    with target_path.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    relative = "/assets/images/" + target_path.name
    # Sincronizar imagen mediante Git (Git Credential Manager).
    try:
        from .git_sync import sync_paths
        sync_paths([f"docs/assets/images/{target_path.name}"], f"Subir imagen {target_path.name}")
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "path": relative, "filename": target_path.name}


# Servir UI y sitio.
if ADMIN_UI_DIR.exists():
    app.mount("/admin", StaticFiles(directory=str(ADMIN_UI_DIR), html=True), name="admin")

if SITE_DIR.exists():
    app.mount("/", StaticFiles(directory=str(SITE_DIR), html=True), name="site")


def migrate_from_markdown() -> int:
    init_db()
    db = SessionLocal()
    count = 0
    try:
        for collection, schema in SCHEMAS.items():
            directory = PROJECT_ROOT / schema["folder"]
            if not directory.is_dir():
                continue
            for path in sorted(directory.glob("*.md")):
                text = path.read_text(encoding="utf-8")
                import re as _re

                match = _re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, _re.S)
                if not match:
                    continue
                try:
                    meta = yaml.safe_load(match.group(1)) or {}
                except yaml.YAMLError:
                    continue
                if not isinstance(meta, dict):
                    continue
                id_field = schema["id_field"]
                record_id = str(meta.get(id_field) or path.stem).strip()
                if not record_id:
                    continue
                existing = db.query(ContentRecord).filter_by(collection=collection, record_id=record_id).first()
                if existing:
                    continue
                meta.pop(id_field, None)
                db.add(ContentRecord(collection=collection, record_id=record_id, data=json_dumps(meta), body=match.group(2).strip()))
                count += 1
        db.commit()
        return count
    finally:
        db.close()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.admin_main:app", host="127.0.0.1", port=int(os.environ.get("LUDATAM_ADMIN_PORT", "8000")), log_level="info")
