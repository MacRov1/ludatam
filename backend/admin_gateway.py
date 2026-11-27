# -*- coding: utf-8 -*-
"""Gateway local que protege el panel Decap y sirve el sitio público."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Iterable

import yaml
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from .admin_auth import (
    COOKIE_NAME,
    SESSION_MAX_AGE,
    issue_session,
    read_session,
    verify_credentials,
)

MKDOCKS_BASE = "http://127.0.0.1:8001"
DECAP_BASE = "http://127.0.0.1:8081"

SKIP_REQUEST_HEADERS = {
    "host",
    "content-length",
    "connection",
    "cookie",
    "accept-encoding",
}
SKIP_RESPONSE_HEADERS = {
    "connection",
    "keep-alive",
    "content-length",
    "transfer-encoding",
    "upgrade",
    "proxy-authenticate",
    "proxy-authorization",
}

METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]

# ---------------------------------------------------------------------------
# Protección de identificadores al guardar desde Decap
# ---------------------------------------------------------------------------
# Decap agrega un sufijo (-1, -2, ...) al nombre del archivo cuando el slug ya
# existe, pero deja intacto el campo identificador. Eso produce fichas
# duplicadas o inaccesibles. El gateway revisa el guardado antes de escribir
# en disco y lo rechaza con un mensaje accionable.
ROOT = Path(__file__).resolve().parent.parent
ADMIN_CONFIG = ROOT / "admin" / "config.yml"
ADMIN_LOG = ROOT / "logs" / "admin.log"
FRONT_MATTER_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", re.S)

admin_log = logging.getLogger("ludatam.admin")
if not admin_log.handlers:
    try:
        ADMIN_LOG.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(ADMIN_LOG, encoding="utf-8")
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
        )
        admin_log.addHandler(handler)
        admin_log.setLevel(logging.INFO)
    except OSError:
        pass

_COLLECTION_CACHE: dict[str, object] = {"mtime": None, "schemas": {}}


def _collection_schemas() -> dict[str, dict]:
    """Esquema mínimo de las colecciones de contenido, leído de admin/config.yml."""
    try:
        mtime = ADMIN_CONFIG.stat().st_mtime_ns
    except OSError:
        return _COLLECTION_CACHE["schemas"]  # type: ignore[return-value]
    if _COLLECTION_CACHE.get("mtime") == mtime:
        return _COLLECTION_CACHE["schemas"]  # type: ignore[return-value]

    schemas: dict[str, dict] = {}
    try:
        config = yaml.safe_load(ADMIN_CONFIG.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return schemas

    for collection in config.get("collections", []):
        folder = str(collection.get("folder") or "").replace("\\", "/").strip("/")
        id_field = collection.get("identifier_field")
        if not folder.startswith("content/") or not id_field:
            continue
        pattern = None
        message = ""
        for field in collection.get("fields", []):
            if field.get("name") != id_field:
                continue
            raw_pattern = field.get("pattern")
            if isinstance(raw_pattern, list) and raw_pattern:
                pattern = str(raw_pattern[0])
                if len(raw_pattern) > 1:
                    message = str(raw_pattern[1])
            elif isinstance(raw_pattern, str):
                pattern = raw_pattern
            break
        schemas[folder] = {
            "id_field": str(id_field),
            "pattern": pattern,
            "message": message,
        }

    _COLLECTION_CACHE["mtime"] = mtime
    _COLLECTION_CACHE["schemas"] = schemas
    return schemas


def _read_meta(path: Path) -> dict | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    match = FRONT_MATTER_RE.match(text)
    if not match:
        return None
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        return None
    return meta if isinstance(meta, dict) else None


def _suggest_next_id(folder: Path, id_field: str, current: str) -> str:
    """Sugiere el siguiente identificador libre conservando el prefijo."""
    if "-" not in current:
        return ""
    prefix, _, suffix = current.rpartition("-")
    if not suffix.isdigit():
        return ""
    width = len(suffix)
    highest = 0
    if folder.is_dir():
        for candidate in folder.glob("*.md"):
            meta = _read_meta(candidate)
            if not meta:
                continue
            other = str(meta.get(id_field) or "")
            other_prefix, _, other_suffix = other.rpartition("-")
            if other_prefix == prefix and other_suffix.isdigit():
                highest = max(highest, int(other_suffix))
    return f"{prefix}-{highest + 1:0{width}d}"


def _reject(message: str, detail: str) -> JSONResponse:
    admin_log.warning("Guardado rechazado: %s (%s)", message, detail)
    return JSONResponse({"error": message}, status_code=422)


def _guard_persist_entry(payload) -> JSONResponse | None:
    """Valida identificadores antes de que Decap escriba en content/."""
    if not isinstance(payload, dict) or payload.get("action") != "persistEntry":
        return None
    params = payload.get("params")
    if not isinstance(params, dict):
        return None

    data_files = params.get("dataFiles")
    if not isinstance(data_files, list):
        entry = params.get("entry")
        data_files = [entry] if isinstance(entry, dict) else []
    if not data_files:
        return None

    schemas = _collection_schemas()
    for item in data_files:
        if not isinstance(item, dict):
            continue
        path_value = item.get("path")
        raw = item.get("raw")
        if not isinstance(path_value, str) or not isinstance(raw, str):
            continue
        path = Path(path_value.replace("\\", "/"))
        if path.suffix != ".md" or len(path.parts) < 3 or path.parts[0] != "content":
            continue
        folder_key = "/".join(path.parts[:2])
        schema = schemas.get(folder_key)
        if not schema:
            continue

        meta = None
        match = FRONT_MATTER_RE.match(raw)
        if match:
            try:
                parsed = yaml.safe_load(match.group(1)) or {}
                meta = parsed if isinstance(parsed, dict) else None
            except yaml.YAMLError:
                meta = None
        if meta is None:
            return _reject(
                "No se pudo leer el front matter del registro; no se guardó el archivo.",
                path_value,
            )

        id_field = schema["id_field"]
        record_id = str(meta.get(id_field) or "").strip()
        if not record_id:
            return _reject(
                f"Falta el campo obligatorio '{id_field}'; no se guardó el archivo.",
                path_value,
            )

        pattern = schema.get("pattern")
        if pattern and not re.fullmatch(str(pattern), record_id):
            hint = schema.get("message") or pattern
            return _reject(
                f"El identificador '{record_id}' no cumple el formato requerido ({hint}).",
                path_value,
            )

        new_path_value = item.get("newPath")
        new_path = (
            Path(str(new_path_value).replace("\\", "/"))
            if isinstance(new_path_value, str) and new_path_value.strip()
            else None
        )
        effective = new_path or path
        if effective.stem != record_id:
            folder = ROOT / folder_key
            suggestion = _suggest_next_id(folder, id_field, record_id)
            suggestion_text = f" Usá un identificador libre como '{suggestion}'." if suggestion else ""
            existing = folder / f"{record_id}.md"
            if existing.is_file():
                message = (
                    f"El identificador '{record_id}' ya existe en "
                    f"{existing.relative_to(ROOT).as_posix()}. Decap intentó guardar "
                    f"como '{effective.name}'.{suggestion_text} También podés editar "
                    "el registro existente."
                )
            else:
                message = (
                    f"El identificador '{record_id}' no coincide con el nombre de archivo "
                    f"'{effective.name}'. El archivo debe llamarse '{record_id}.md'."
                    f"{suggestion_text}"
                )
            return _reject(message, path_value)

        if new_path is not None:
            if new_path.parts[:2] != path.parts[:2]:
                return _reject(
                    "El registro no puede cambiar de colección al guardarse.",
                    path_value,
                )
            if new_path != path and (ROOT / new_path).exists():
                return _reject(
                    f"Ya existe un archivo en '{new_path.as_posix()}'; no se guardó el registro.",
                    path_value,
                )

        exclude = {path.as_posix()}
        if new_path is not None:
            exclude.add(new_path.as_posix())
        folder = ROOT / folder_key
        for other in folder.glob("*.md"):
            if other.relative_to(ROOT).as_posix() in exclude:
                continue
            other_meta = _read_meta(other)
            if not other_meta:
                continue
            other_id = str(other_meta.get(id_field) or "").strip()
            if other_id == record_id:
                suggestion = _suggest_next_id(folder, id_field, record_id)
                suggestion_text = (
                    f" Usá un identificador libre como '{suggestion}'." if suggestion else ""
                )
                return _reject(
                    f"El identificador '{record_id}' ya está usado por "
                    f"'{other.relative_to(ROOT).as_posix()}'.{suggestion_text} "
                    "No se guardó ningún archivo.",
                    path_value,
                )

    return None


LOGOUT_BAR = """
<div id="ludatam-admin-bar" style="position:fixed;top:0;left:0;right:0;z-index:99999;
     display:flex;align-items:center;justify-content:space-between;gap:1rem;
     padding:0.45rem 1rem;background:#3949ab;color:#fff;
     font:600 0.85rem/1.2 system-ui,-apple-system,'Segoe UI',sans-serif;
     box-shadow:0 2px 8px rgba(0,0,0,.18)">
  <span>Administración local de LUDATAM</span>
  <a href="/admin/logout" style="color:#fff;text-decoration:underline">Cerrar sesión</a>
</div>
<style>body{padding-top:2.6rem !important}</style>
"""

# Decap muestra su propio botón de acceso incluso cuando el proxy ya está
# autenticado por la cookie del gateway. Este script solo pulsa ese botón;
# la validación de credenciales ya ocurrió en el servidor.
AUTO_LOGIN_SCRIPT = """
<script>
(function () {
  function clickDecapLogin() {
    var buttons = Array.prototype.slice.call(document.querySelectorAll('button'));
    var button = buttons.find(function (candidate) {
      return /^Iniciar sesión$/i.test((candidate.textContent || '').trim());
    });
    if (!button || button.dataset.ludatamAutoLogin) return false;
    button.dataset.ludatamAutoLogin = '1';
    button.click();
    return true;
  }
  if (clickDecapLogin()) return;
  var observer = new MutationObserver(function () {
    if (clickDecapLogin()) observer.disconnect();
  });
  observer.observe(document.body, { childList: true, subtree: true });
})();
</script>
"""

NO_STORE = {"Cache-Control": "no-store"}

app = FastAPI(
    title="LUDATAM Admin Gateway",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _session_email(request: Request) -> str | None:
    return read_session(request.cookies.get(COOKIE_NAME))


def _filtered_headers(headers: Iterable[tuple[str, str]], skip: set[str]) -> dict[str, str]:
    return {
        key: value
        for key, value in headers
        if key.lower() not in skip
    }


def _inject_admin_ui(html: str) -> str:
    injected = LOGOUT_BAR + AUTO_LOGIN_SCRIPT
    lowered = html.lower()
    if "</body>" in lowered:
        position = lowered.rfind("</body>")
        return html[:position] + injected + html[position:]
    return html + injected


async def _proxy(request: Request, base: str, body: bytes | None = None) -> Response:
    query = request.url.query
    url = base + (f"?{query}" if query else "")
    if body is None and request.method not in ("GET", "HEAD"):
        body = await request.body()
    headers = _filtered_headers(request.headers.items(), SKIP_REQUEST_HEADERS)

    upstream = urllib.request.Request(
        url,
        data=body if body else None,
        headers=headers,
        method=request.method,
    )

    try:
        with urllib.request.urlopen(upstream, timeout=30) as response:
            content = response.read()
            status = response.status
            response_headers = _filtered_headers(
                response.headers.items(), SKIP_RESPONSE_HEADERS
            )
    except urllib.error.HTTPError as exc:
        content = exc.read()
        status = exc.code
        response_headers = _filtered_headers(
            exc.headers.items(), SKIP_RESPONSE_HEADERS
        )
    except urllib.error.URLError as exc:
        return JSONResponse(
            {"error": f"Servicio local no disponible: {exc.reason}"}, status_code=502
        )

    return Response(content=content, status_code=status, headers=response_headers)


def _login_page(message: str = "") -> str:
    notice = ""
    if message:
        notice = f'<p class="ludatam-login__notice" role="alert">{message}</p>'
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>LUDATAM · Inicio de sesión</title>
  <style>
    body {{ margin:0; min-height:100vh; display:grid; place-items:center;
      font-family:system-ui,-apple-system,'Segoe UI',sans-serif;
      background:#f5f6fa; color:#212121; }}
    .ludatam-login {{ width:min(92vw,24rem); padding:2rem; background:#fff;
      border:1px solid #e0e0e0; border-radius:.75rem;
      box-shadow:0 12px 32px rgba(0,0,0,.08); }}
    .ludatam-login img {{ display:block; width:4.5rem; margin:0 auto 1rem; }}
    h1 {{ margin:0 0 .35rem; font-size:1.35rem; text-align:center; }}
    .ludatam-login__sub {{ margin:0 0 1.25rem; text-align:center; color:#616161; font-size:.9rem; }}
    label {{ display:block; margin:.85rem 0 .3rem; font-weight:600; font-size:.85rem; }}
    input {{ width:100%; box-sizing:border-box; padding:.7rem .8rem;
      border:1px solid #bdbdbd; border-radius:.35rem; font:inherit; }}
    button {{ width:100%; margin-top:1.25rem; padding:.75rem 1rem; border:0;
      border-radius:.35rem; background:#3949ab; color:#fff; font:inherit;
      font-weight:700; cursor:pointer; }}
    button:hover {{ background:#303f9f; }}
    .ludatam-login__notice {{ margin:1rem 0 0; padding:.7rem .8rem;
      border-radius:.35rem; background:#ffebee; color:#b71c1c; font-size:.9rem; }}
    .ludatam-login__hint {{ margin:1rem 0 0; text-align:center;
      color:#757575; font-size:.78rem; }}
  </style>
</head>
<body>
  <main class="ludatam-login">
    <img src="/assets/images/ludatam-logo.svg" alt="LUDATAM">
    <h1>Administración de LUDATAM</h1>
    <p class="ludatam-login__sub">Acceso local de prueba</p>
    {notice}
    <form method="post" action="/admin/login">
      <label for="email">Correo electrónico</label>
      <input id="email" name="email" type="email" autocomplete="username" required autofocus>

      <label for="password">Contraseña</label>
      <input id="password" name="password" type="password" autocomplete="current-password" required>

      <button type="submit">Iniciar sesión</button>
    </form>
    <p class="ludatam-login__hint">Este acceso es local y no debe usarse en producción.</p>
  </main>
</body>
</html>"""


@app.get("/admin/login", response_class=HTMLResponse)
async def login_page(request: Request, error: str = "", logout: int = 0) -> HTMLResponse:
    if _session_email(request):
        return RedirectResponse("/admin/#/", status_code=302)
    if error == "bad":
        message = "Usuario o contraseña incorrectos."
    elif logout:
        message = "Sesión cerrada correctamente."
    else:
        message = ""
    return HTMLResponse(_login_page(message), headers=NO_STORE)


@app.post("/admin/login")
async def login_submit(request: Request) -> Response:
    raw = (await request.body()).decode("utf-8", errors="replace")
    form = urllib.parse.parse_qs(raw)
    email = form.get("email", [""])[0]
    password = form.get("password", [""])[0]

    if not verify_credentials(email, password):
        return RedirectResponse("/admin/login?error=bad", status_code=303)

    response = RedirectResponse("/admin/#/", status_code=303)
    response.set_cookie(
        COOKIE_NAME,
        issue_session(email),
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        path="/",
        secure=False,
    )
    return response


@app.get("/admin/logout")
async def logout() -> Response:
    response = RedirectResponse("/admin/login?logout=1", status_code=303)
    response.delete_cookie(COOKIE_NAME, path="/", samesite="lax")
    return response


@app.get("/admin/auth-status")
async def auth_status(request: Request) -> JSONResponse:
    email = _session_email(request)
    return JSONResponse({"autenticado": bool(email), "usuario": email})


@app.api_route("/admin/{path:path}", methods=METHODS)
async def admin_gateway(request: Request, path: str) -> Response:
    email = _session_email(request)
    if not email:
        if path.startswith("api/"):
            return JSONResponse({"error": "Sesión no iniciada."}, status_code=401)
        return RedirectResponse("/admin/login", status_code=302)


    if path.startswith("api/"):
        body = await request.body()
        if body:
            try:
                payload = json.loads(body.decode("utf-8", errors="replace"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                payload = None
            rejection = None
            try:
                rejection = _guard_persist_entry(payload)
            except Exception:  # noqa: BLE001 - nunca bloquear un guardado válido
                admin_log.exception("Error inesperado al validar el guardado; se deja pasar")
            if rejection is not None:
                return rejection
        return await _proxy(request, f"{DECAP_BASE}/{path}", body=body)

    response = await _proxy(request, f"{MKDOCKS_BASE}/admin/{path}")
    if "text/html" in response.headers.get("content-type", ""):
        html = response.body.decode("utf-8", errors="replace")
        return HTMLResponse(
            _inject_admin_ui(html),
            status_code=response.status_code,
            headers=NO_STORE,
        )
    if path == "config.yml":
        return Response(
            content=response.body,
            status_code=response.status_code,
            media_type="application/yaml",
        )
    return response


@app.api_route("/livereload/{path:path}", methods=METHODS)
async def livereload_disabled(request: Request, path: str) -> Response:
    return Response(status_code=204)


@app.api_route("/{path:path}", methods=METHODS)
async def public_gateway(request: Request, path: str) -> Response:
    return await _proxy(request, f"{MKDOCKS_BASE}/{path}")
