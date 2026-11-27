#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LUDATAM - Pruebas integrales de contenido y publicación automática.

Requiere el entorno local en marcha:
    python scripts/publish_site.py
    python scripts/serve_site.py --host 127.0.0.1 --port 8001
    npx decap-server
    python -m uvicorn backend.admin_gateway:app --host 127.0.0.1 --port 8000

Verifica, contra el gateway real (8000) y el publicador automático:
  * creación, edición y borrado en las seis colecciones;
  * publicación automática de cada cambio (sin reiniciar servidores);
  * catálogos, fichas y relaciones actualizados;
  * rechazo de identificadores duplicados con sufijo artificial;
  * que un contenido inválido NO reemplace la última versión publicada.

Los registros temporales usan los identificadores ...-099/098/097 y se
eliminan al finalizar, incluso si alguna comprobación falla.
"""

from __future__ import annotations

import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parent.parent
STATUS_FILE = ROOT / ".publish" / "status.json"
ERROR_FILE = ROOT / ".publish" / "last-error.log"
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail and not ok else ""))


def status() -> dict:
    try:
        return json.loads(STATUS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def wait_for(predicate, timeout: float = 90.0, interval: float = 1.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if predicate():
                return True
        except Exception:  # noqa: BLE001 - reintentar mientras el sitio se republica
            pass
        time.sleep(interval)
    return False


jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def http_get(path: str) -> tuple[int, str]:
    try:
        with opener.open(BASE + path, timeout=20) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def api(payload: dict) -> tuple[int, dict | list | None]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        BASE + "/admin/api/v1",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with opener.open(request, timeout=30) as response:
            raw = response.read().decode("utf-8", errors="replace")
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {"error": raw}
        return exc.code, data


def persist(path: str, raw: str, collection: str) -> tuple[int, dict | list | None]:
    return api(
        {
            "branch": "main",
            "action": "persistEntry",
            "params": {
                "branch": "main",
                "dataFiles": [{"path": path, "slug": Path(path).stem, "raw": raw}],
                "assets": [],
                "options": {
                    "collectionName": collection,
                    "commitMessage": f"prueba integral {collection}",
                    "useWorkflow": False,
                    "status": "draft",
                },
            },
        }
    )


def delete(paths: list[str]) -> tuple[int, dict | list | None]:
    return api(
        {
            "branch": "main",
            "action": "deleteFiles",
            "params": {
                "branch": "main",
                "paths": paths,
                "options": {"commitMessage": "limpieza prueba integral", "useWorkflow": False},
            },
        }
    )


def raw_record(collection: str, record_id: str, title: str) -> str:
    editorial = (
        "provisional: true\n"
        "demo: true\n"
        "estado_editorial: \"no_verificado\"\n"
    )
    if collection == "ediciones":
        fields = (
            f"edition_id: {record_id}\n"
            f"title: \"{title}\"\n"
            "year: 2099\n"
            "description: \"Edición temporal de la prueba integral.\"\n"
            "status: \"próxima\"\n"
            + editorial
        )
    elif collection == "juegos":
        fields = (
            f"game_id: {record_id}\n"
            f"title: \"{title}\"\n"
            "edition: ed-2025\n"
            "category: \"prueba\"\n"
            "description: \"Juego temporal de la prueba integral.\"\n"
            "rules: \"Reglas temporales.\"\n"
            + editorial
        )
    elif collection == "participantes":
        fields = (
            f"participant_id: {record_id}\n"
            f"name: \"{title}\"\n"
            "country: \"Argentina\"\n"
            "bio: \"Biografía temporal de la prueba integral.\"\n"
            + editorial
        )
    elif collection == "actividades":
        fields = (
            f"activity_id: {record_id}\n"
            f"title: \"{title}\"\n"
            "edition: ed-2025\n"
            "type: \"prueba\"\n"
            "duration: \"30 min\"\n"
            "participants: [part-001]\n"
            "description: \"Actividad temporal de la prueba integral.\"\n"
            "venue: \"Sala temporal\"\n"
            "schedule_date: \"2025-06-13\"\n"
            "start_time: \"19:00\"\n"
            "end_time: \"19:30\"\n"
            + editorial
        )
    elif collection == "conferencias":
        fields = (
            f"conference_id: {record_id}\n"
            f"title: \"{title}\"\n"
            "edition: ed-2025\n"
            "speaker: \"Ponente temporal\"\n"
            "duration: \"30 min\"\n"
            "participants: [part-001]\n"
            "description: \"Conferencia temporal de la prueba integral.\"\n"
            "topics: [\"prueba\"]\n"
            + editorial
        )
    else:
        fields = (
            f"news_id: {record_id}\n"
            f"title: \"{title}\"\n"
            "date: \"2026-11-25\"\n"
            "category: \"prueba\"\n"
            "content: \"Contenido temporal de la prueba integral.\"\n"
            "edition: ed-2025\n"
            + editorial
        )
    return f"---\n{fields}---\n# {title}\n\nRegistro temporal de la prueba integral.\n"


FIXTURES = [
    ("ediciones", "ed-2099", "Edición temporal de prueba", "/ediciones/"),
    ("juegos", "game-098", "Juego temporal de prueba", "/catalogo-juegos/"),
    ("participantes", "part-099", "Participante temporal de prueba", "/participantes/"),
    ("actividades", "act-099", "Actividad temporal de prueba", "/actividades/"),
    ("conferencias", "conf-099", "Conferencia temporal de prueba", "/conferencias/"),
    ("novedades", "news-099", "Novedad temporal de prueba", "/novedades/"),
]


def main() -> int:
    print("=" * 74)
    print("LUDATAM - PRUEBAS INTEGRALES DE CONTENIDO Y PUBLICACIÓN AUTOMÁTICA")
    print("=" * 74)

    status_code, _ = http_get("/")
    check("sitio público disponible", status_code == 200, str(status_code))

    # Las credenciales de prueba son locales y no se publican en el repositorio.
    # Aqui solo se verifica que la pantalla de acceso este disponible.
    try:
        with opener.open(BASE + "/admin/login", timeout=20) as response:
            login_status = response.status
    except urllib.error.HTTPError as exc:
        login_status = exc.code
    check("pantalla de acceso administrativo disponible", login_status == 200, str(login_status))

    paths = []
    for collection, record_id, title, _ in FIXTURES:
        path = f"content/{collection}/{record_id}.md"
        paths.append(path)
        code, data = persist(path, raw_record(collection, record_id, title), collection)
        check(f"crear {collection}/{record_id}", code == 200, f"{code} {data}")
        check(f"archivo creado {record_id}", (ROOT / path).is_file())

    all_created = wait_for(
        lambda: all(http_get(f"/{c}/{rid}/")[0] == 200 for c, rid, *_ in FIXTURES)
    )
    check("publicación automática de las seis altas", all_created)

    for collection, record_id, title, catalog in FIXTURES:
        code, html = http_get(catalog)
        check(f"catálogo {catalog} incluye {record_id}", code == 200 and record_id in html)
        code, html = http_get(f"/{collection}/{record_id}/")
        check(f"ficha {record_id} publicada", code == 200 and title in html)

    edited_title = "Registro temporal editado"
    for collection, record_id, _, _ in FIXTURES:
        code, data = persist(
            f"content/{collection}/{record_id}.md",
            raw_record(collection, record_id, edited_title),
            collection,
        )
        check(f"editar {collection}/{record_id}", code == 200, f"{code} {data}")

    all_edited = wait_for(
        lambda: all(
            edited_title in http_get(f"/{c}/{rid}/")[1]
            for c, rid, *_ in FIXTURES
        )
    )
    check("publicación automática de las seis ediciones", all_edited)

    # Duplicado: el gateway debe rechazarlo antes de escribir.
    duplicate_raw = (ROOT / "content" / "juegos" / "game-004.md").read_text(encoding="utf-8")
    code, data = persist("content/juegos/game-004-1.md", duplicate_raw, "juegos")
    check("duplicado con sufijo rechazado (422)", code == 422, f"{code} {data}")
    check("no se creó game-004-1.md", not (ROOT / "content" / "juegos" / "game-004-1.md").exists())

    # Borrado de las seis fixtures (una sola operación).
    code, data = delete(paths)
    check("borrar las seis fixtures", code == 200, f"{code} {data}")
    all_deleted = wait_for(
        lambda: all(http_get(f"/{c}/{rid}/")[0] == 404 for c, rid, *_ in FIXTURES)
    )
    check("publicación automática de los seis borrados", all_deleted)
    check("archivos temporales eliminados", not any((ROOT / path).exists() for path in paths))

    # Contenido inválido: no debe reemplazar el sitio publicado.
    invalid_path = "content/juegos/game-097.md"
    invalid_raw = (
        "---\n"
        "game_id: game-097\n"
        "provisional: true\n"
        "demo: false\n"
        "---\n"
        "# Registro inválido\n"
    )
    code, data = persist(invalid_path, invalid_raw, "juegos")
    check("contenido inválido aceptado por el CMS para probar la compuerta", code == 200, f"{code} {data}")
    invalid_detected = wait_for(lambda: status().get("estado") == "error_validacion", timeout=40)
    check("el publicador detecta el contenido inválido", invalid_detected, str(status()))
    code, html = http_get("/catalogo-juegos/")
    check("la última versión válida sigue publicada", code == 200 and "game-004" in html)
    error_text = ERROR_FILE.read_text(encoding="utf-8", errors="replace") if ERROR_FILE.exists() else ""
    check("el error registra el archivo y el campo", "game-097" in error_text and "campo" in error_text)

    delete([invalid_path])
    recovered = wait_for(lambda: status().get("estado") == "publicado", timeout=90)
    check("el publicador se recupera al corregir el contenido", recovered, str(status()))
    check("el registro inválido no quedó publicado", http_get("/juegos/game-097/")[0] == 404)

    # Limpieza de seguridad.
    leftovers = [path for path in paths + [invalid_path] if (ROOT / path).exists()]
    if leftovers:
        delete(leftovers)
        wait_for(lambda: not any((ROOT / path).exists() for path in leftovers), timeout=30)

    failed = [item for item in RESULTS if not item[1]]
    print()
    print("=" * 74)
    print(f"RESUMEN: {len(RESULTS) - len(failed)} PASS / {len(failed)} FAIL / {len(RESULTS)} comprobaciones")
    print("=" * 74)
    if failed:
        for name, _, detail in failed:
            print(f"  - {name}: {detail}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
