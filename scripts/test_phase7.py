# -*- coding: utf-8 -*-
"""LUDATAM - Pruebas de administración de FASE 7.

Verifica, contra el proxy local de Decap (npx decap-server, puerto 8081), que
el panel pueda administrar los seis contenidos y las imágenes del sitio:

  * listar registros de cada colección;
  * crear un registro de prueba, leerlo, editarlo y borrarlo;
  * subir una imagen de prueba, listarla y borrarla.

Los registros e imágenes creados llevan el sufijo "test-fase7" y se eliminan al
final, aunque alguna comprobación falle. No se toca ningún dato real.

Uso: python scripts/test_phase7.py
     (requiere `npx decap-server` en ejecución en 127.0.0.1:8081)
"""

from __future__ import annotations

import base64
import json
import re
import sys
import urllib.request
import urllib.error
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PROXY = "http://127.0.0.1:8081/api/v1"
SUFFIX = "test-fase7"
PNG_1x1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
    "/w8AAusB9Y3fYlkAAAAASUVORK5CYII="
)

RESULTS: list[tuple[str, bool, str]] = []
CLEANUP: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(condition), detail))
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" - {detail}" if detail and not condition else ""))


def api(payload: dict) -> tuple[int, dict | list | None]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        PROXY,
        data=body,
        headers={"Content-Type": "application/json", "Origin": "http://127.0.0.1:8000"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {"error": raw}
        return exc.code, data
    except OSError as exc:
        return 0, {"error": str(exc)}


def _collection_folders() -> list[tuple[str, str]]:
    import yaml

    config = yaml.safe_load((BASE / "admin" / "config.yml").read_text(encoding="utf-8"))
    folders = []
    for collection in config.get("collections", []):
        folder = collection.get("folder")
        if folder:
            folders.append((collection["name"], folder))
    return folders


def _sample_record(name: str) -> str:
    id_field = {
        "ediciones": ("edition_id", f"ed-9999"),
        "juegos": ("game_id", f"game-test{SUFFIX}"),
        "actividades": ("activity_id", f"act-test{SUFFIX}"),
        "participantes": ("participant_id", f"part-test{SUFFIX}"),
        "conferencias": ("conference_id", f"conf-test{SUFFIX}"),
        "novedades": ("news_id", f"news-test{SUFFIX}"),
    }[name]
    key, value = id_field
    return (
        "---\n"
        f"{key}: {value}\n"
        "title: \"Registro de prueba FASE 7\"\n"
        "description: |\n"
        "  Registro sintético creado por scripts/test_phase7.py. No es contenido institucional.\n"
        "provisional: true\n"
        "---\n"
        "# Registro de prueba FASE 7\n\n"
        "Este archivo es temporal y se borra al terminar las pruebas.\n"
    )


def test_connectivity() -> bool:
    print("=" * 70)
    print("LUDATAM - PRUEBAS DE ADMINISTRACIÓN DECAP (FASE 7)")
    print("=" * 70)
    print("\n[1] Conectividad con el proxy local")
    status, data = api({"action": "info", "params": {}})
    ok = status == 200 and isinstance(data, dict) and data.get("type") == "local_fs"
    check("Proxy local responde (local_fs)", ok, f"HTTP {status}: {data}")
    return ok


def test_collections() -> None:
    print("\n[2] Listado y ciclo de vida en las seis colecciones")
    for name, folder in _collection_folders():
        status, entries = api(
            {
                "action": "entriesByFolder",
                "params": {"branch": "main", "folder": folder, "extension": "md", "depth": 1},
            }
        )
        listed = isinstance(entries, list)
        check(f"Listar colección «{name}»", status == 200 and listed, f"HTTP {status}")

        record = _sample_record(name)
        path = f"{folder}/{SUFFIX}-{name}.md"
        create_status, create_data = api(
            {
                "action": "persistEntry",
                "params": {
                    "branch": "main",
                    "entry": {"slug": f"{SUFFIX}-{name}", "path": path, "raw": record},
                    "assets": [],
                    "options": {
                        "collectionName": name,
                        "commitMessage": "FASE 7 - registro de prueba",
                        "useWorkflow": False,
                        "status": "clean",
                    },
                },
            }
        )
        created = create_status == 200
        check(f"Crear registro de prueba en «{name}»", created, json.dumps(create_data, ensure_ascii=False)[:300])
        if created:
            CLEANUP.append(str(BASE / path))
            exists = (BASE / path).is_file()
            check(f"El registro de «{name}» quedó en disco", exists)

            status, got = api(
                {"action": "getEntry", "params": {"branch": "main", "path": path}}
            )
            got_raw = (got or {}).get("data") if isinstance(got, dict) else None
            check(
                f"Leer registro de «{name}»",
                status == 200 and isinstance(got_raw, str) and "FASE 7" in got_raw,
            )

            updated = record.replace("Registro sintético", "Registro sintético editado")
            edit_status, edit_data = api(
                {
                    "action": "persistEntry",
                    "params": {
                        "branch": "main",
                        "entry": {"slug": f"{SUFFIX}-{name}", "path": path, "raw": updated},
                        "assets": [],
                        "options": {
                            "collectionName": name,
                            "commitMessage": "FASE 7 - edición de prueba",
                            "useWorkflow": False,
                            "status": "clean",
                        },
                    },
                }
            )
            check(f"Editar registro de «{name}»", edit_status == 200, json.dumps(edit_data, ensure_ascii=False)[:200])

            status, got = api(
                {"action": "getEntry", "params": {"branch": "main", "path": path}}
            )
            got_raw = (got or {}).get("data") if isinstance(got, dict) else ""
            check(
                f"La edición se guardó en «{name}»",
                isinstance(got_raw, str) and "editado" in got_raw,
            )


def test_media() -> None:
    print("\n[3] Imágenes del panel")
    image_path = f"docs/assets/images/{SUFFIX}.png"
    image_abs = BASE / image_path
    status, data = api(
        {
            "action": "persistMedia",
            "params": {
                "branch": "main",
                "asset": {
                    "path": image_path,
                    "content": base64.b64encode(PNG_1x1).decode("ascii"),
                    "encoding": "base64",
                },
                "options": {"commitMessage": "FASE 7 - imagen de prueba"},
            },
        }
    )
    check("Subir imagen de prueba", status == 200, json.dumps(data, ensure_ascii=False)[:300])
    if status == 200 and image_abs.is_file():
        CLEANUP.append(str(image_abs))

        status, media = api(
            {"action": "getMedia", "params": {"branch": "main", "mediaFolder": "docs/assets/images"}}
        )
        names = [item.get("name", "") for item in media] if isinstance(media, list) else []
        check("La imagen aparece en la biblioteca", status == 200 and f"{SUFFIX}.png" in names, f"{names[:5]}")

        status, data = api(
            {
                "action": "deleteFile",
                "params": {"branch": "main", "path": image_path, "options": {"commitMessage": "FASE 7 - borrar imagen de prueba"}},
            }
        )
        if status == 200 and not image_abs.is_file():
            check("Borrar imagen de prueba", True)
            CLEANUP.remove(str(image_abs))
        else:
            check("Borrar imagen de prueba", False, f"HTTP {status}")


def cleanup() -> None:
    print("\n[4] Limpieza de archivos de prueba")
    leftovers = []
    for item in CLEANUP:
        try:
            Path(item).unlink(missing_ok=True)
        except OSError as exc:
            leftovers.append(f"{item}: {exc}")
    check("Sin archivos de prueba restantes", not leftovers, "; ".join(leftovers))


def summarize() -> int:
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = len(RESULTS) - passed
    print("\n" + "=" * 70)
    print(f"RESUMEN: {passed} PASS / {failed} FAIL / {len(RESULTS)} comprobaciones")
    print("=" * 70)
    if failed:
        print("\nComprobaciones fallidas:")
        for name, ok, detail in RESULTS:
            if not ok:
                print(f"  - {name}: {detail}")
        return 1
    return 0


def main() -> int:
    try:
        if not test_connectivity():
            print("\nEl proxy local de Decap no está disponible en 127.0.0.1:8081.")
            print("Iniciálo con: npx decap-server")
            cleanup()
            return 1
        test_collections()
        test_media()
        cleanup()
        return summarize()
    finally:
        # Última línea de defensa: borrar cualquier archivo test-fase7 que haya quedado.
        for pattern in ("content/*/test-fase7*.md", "docs/assets/images/test-fase7*.png"):
            for stray in Path(BASE).glob(pattern):
                stray.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
