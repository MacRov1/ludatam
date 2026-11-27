#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LUDATAM - Publicación automática del sitio.

Flujo:
    content/ (Decap CMS) -> detección de cambios -> validación -> mkdocs build
    -> intercambio atómico de site/ -> sitio público actualizado.

Garantías:
    * Debounce: espera a que terminen las escrituras antes de construir.
    * Un solo build a la vez (bloqueo en .publish/publish.lock).
    * Si la validación o el build fallan, NO se publica nada: site/ conserva
      la última versión válida y el error queda registrado.
    * El build se hace en .publish/builds/<fecha>/ y recién se intercambia
      por site/ cuando terminó correctamente.
    * Detecta creación, edición y borrado (se reconstruye todo el sitio).

Uso:
    python scripts/publish_site.py             # vigila y publica continuamente
    python scripts/publish_site.py --once      # valida, construye y publica una vez
    python scripts/publish_site.py --once --no-validate

Registros:
    logs/publish.log          historial legible
    .publish/status.json      último resultado (para diagnóstico)
    .publish/last-error.log   detalle del último fallo
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "site"
PUBLISH_DIR = ROOT / ".publish"
BUILDS_DIR = PUBLISH_DIR / "builds"
LOGS_DIR = ROOT / "logs"
LOG_FILE = LOGS_DIR / "publish.log"
ERROR_FILE = PUBLISH_DIR / "last-error.log"
STATUS_FILE = PUBLISH_DIR / "status.json"
LOCK_FILE = PUBLISH_DIR / "publish.lock"
INSTANCE_LOCK_FILE = PUBLISH_DIR / "publisher.instance.lock"
LAST_SNAPSHOT_FILE = PUBLISH_DIR / "last-snapshot.json"

WATCH_DIRS = (
    ROOT / "content",
    ROOT / "docs",
    ROOT / "hooks",
    ROOT / "theme_overrides",
    ROOT / "overrides",
)
WATCH_FILES = (
    ROOT / "mkdocs.yml",
    ROOT / "admin" / "config.yml",
)
EXCLUDED_PARTS = {".git", "__pycache__", "node_modules", ".publish", "site", "logs"}

DEFAULT_INTERVAL = 0.75
DEFAULT_DEBOUNCE = 1.75
LOCK_STALE_SECONDS = 15 * 60

log = logging.getLogger("ludatam.publish")


def configure_logging() -> None:
    if log.handlers:
        return
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    PUBLISH_DIR.mkdir(parents=True, exist_ok=True)
    log.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    log.addHandler(console)

    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(formatter)
    log.addHandler(file_handler)


def write_status(**values) -> None:
    """Escribe el estado de publicación de forma atómica."""
    PUBLISH_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"actualizado": datetime.now().isoformat(timespec="seconds"), **values}
    temp = STATUS_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, STATUS_FILE)


def snapshot() -> dict[str, tuple[int, int]]:
    """Huella (mtime, tamaño) de todo lo que afecta al sitio."""
    items: dict[str, tuple[int, int]] = {}

    def add(path: Path) -> None:
        if not path.is_file():
            return
        if any(part in EXCLUDED_PARTS for part in path.relative_to(ROOT).parts):
            return
        try:
            stat = path.stat()
        except OSError:
            return
        items[path.relative_to(ROOT).as_posix()] = (stat.st_mtime_ns, stat.st_size)

    for base in WATCH_DIRS:
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            add(path)
    for path in WATCH_FILES:
        add(path)
    return items


def _lock_owner_alive() -> bool:
    """Indica si el proceso que creó el bloqueo sigue vivo.

    Si no se puede leer el PID se asume que sí, para no pisar una publicación
    real. En Windows se consulta con OpenProcess; `os.kill` no es seguro allí.
    """
    try:
        pid = int(LOCK_FILE.read_text(encoding="ascii", errors="ignore").strip())
    except (OSError, ValueError):
        return True
    if pid == os.getpid():
        return False
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return True
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def acquire_lock() -> bool:
    PUBLISH_DIR.mkdir(parents=True, exist_ok=True)
    for attempt in range(2):
        try:
            descriptor = os.open(LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(descriptor, str(os.getpid()).encode("ascii"))
            os.close(descriptor)
            return True
        except FileExistsError:
            try:
                age = time.time() - LOCK_FILE.stat().st_mtime
            except OSError:
                age = 0
            owner_alive = _lock_owner_alive()
            if attempt == 0 and (age > LOCK_STALE_SECONDS or not owner_alive):
                motivo = (
                    f"proceso {LOCK_FILE.read_text(encoding='ascii', errors='ignore').strip()} inexistente"
                    if not owner_alive
                    else f"abandonado hace {age:.0f} s"
                )
                log.warning("Bloqueo %s; se elimina", motivo)
                try:
                    LOCK_FILE.unlink()
                except OSError:
                    pass
                continue
            return False
    return False


def release_lock() -> None:
    try:
        LOCK_FILE.unlink()
    except OSError:
        pass


def _instance_owner_alive() -> bool:
    try:
        pid = int(INSTANCE_LOCK_FILE.read_text(encoding="ascii", errors="ignore").strip())
    except (OSError, ValueError):
        return False
    if pid == os.getpid():
        return False
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return True
            return code.value == 259
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def acquire_instance_lock() -> bool:
    PUBLISH_DIR.mkdir(parents=True, exist_ok=True)
    if INSTANCE_LOCK_FILE.exists():
        try:
            pid = int(INSTANCE_LOCK_FILE.read_text(encoding="ascii", errors="ignore").strip())
        except (OSError, ValueError):
            pid = 0
        if pid and pid != os.getpid() and _instance_owner_alive():
            return False
        try:
            INSTANCE_LOCK_FILE.unlink()
        except OSError:
            pass
    try:
        INSTANCE_LOCK_FILE.write_text(str(os.getpid()), encoding="ascii")
        return True
    except OSError:
        return False


def release_instance_lock() -> None:
    try:
        if INSTANCE_LOCK_FILE.exists():
            pid = int(INSTANCE_LOCK_FILE.read_text(encoding="ascii", errors="ignore").strip())
            if pid == os.getpid():
                INSTANCE_LOCK_FILE.unlink()
    except (OSError, ValueError):
        pass


def _read_last_snapshot() -> dict | None:
    try:
        return json.loads(LAST_SNAPSHOT_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _write_last_snapshot(data: dict) -> None:
    try:
        PUBLISH_DIR.mkdir(parents=True, exist_ok=True)
        temp = LAST_SNAPSHOT_FILE.with_suffix(".json.tmp")
        temp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(temp, LAST_SNAPSHOT_FILE)
    except OSError:
        pass


def run_command(command: list[str], label: str) -> tuple[bool, str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("NO_MKDOCS_2_WARNING", "1")
    log.info("%s: %s", label, " ".join(command))
    try:
        completed = subprocess.run(
            command,
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=900,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"{label}: no se pudo ejecutar ({exc})"
    output = (completed.stdout or "") + (completed.stderr or "")
    if completed.returncode != 0:
        return False, output.strip() or f"{label}: código {completed.returncode}"
    return True, output.strip()


def swap_site(build_dir: Path) -> bool:
    """Intercambia site/ por el build nuevo, conservando el anterior."""
    previous = PUBLISH_DIR / "previous"
    last_error: Exception | None = None
    for _ in range(20):
        try:
            if previous.exists():
                shutil.rmtree(previous, ignore_errors=True)
            moved_old = False
            if SITE_DIR.exists():
                os.replace(SITE_DIR, previous)
                moved_old = True
            try:
                os.replace(build_dir, SITE_DIR)
            except Exception:
                if moved_old and previous.exists() and not SITE_DIR.exists():
                    os.replace(previous, SITE_DIR)
                raise
            if previous.exists():
                shutil.rmtree(previous, ignore_errors=True)
            return True
        except (PermissionError, OSError) as exc:
            last_error = exc
            time.sleep(0.25)
    log.error("No se pudo intercambiar site/: %s", last_error)
    return False


def prune_builds(keep: int = 2) -> None:
    if not BUILDS_DIR.is_dir():
        return
    builds = sorted((p for p in BUILDS_DIR.iterdir() if p.is_dir()), key=lambda p: p.name)
    for old in builds[:-keep]:
        shutil.rmtree(old, ignore_errors=True)


def publish(validate: bool = True) -> bool:
    """Valida, construye y publica. Devuelve True solo si el sitio se actualizó."""
    configure_logging()
    if not acquire_lock():
        log.warning("Ya hay una publicación en curso; se omite este intento")
        return False

    started = time.time()
    current_snapshot = snapshot()
    build_dir = BUILDS_DIR / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    try:
        if validate:
            ok, output = run_command(
                [sys.executable, str(ROOT / "scripts" / "validate_contents.py")],
                "Validación",
            )
            if not ok:
                ERROR_FILE.write_text(output + "\n", encoding="utf-8")
                log.error("Validación fallida; se conserva la última versión publicada")
                for line in output.splitlines():
                    if line.strip():
                        log.error("  %s", line)
                write_status(
                    estado="error_validacion",
                    detalle=output.splitlines()[-1] if output else "Error de validación",
                    duracion=round(time.time() - started, 1),
                )
                shutil.rmtree(build_dir, ignore_errors=True)
                return False

        BUILDS_DIR.mkdir(parents=True, exist_ok=True)
        ok, output = run_command(
            [
                sys.executable,
                "-m",
                "mkdocs",
                "build",
                "--clean",
                "--site-dir",
                str(build_dir),
            ],
            "Build",
        )
        if not ok:
            ERROR_FILE.write_text(output + "\n", encoding="utf-8")
            log.error("Build fallido; se conserva la última versión publicada")
            for line in output.splitlines()[-20:]:
                if line.strip():
                    log.error("  %s", line)
            write_status(
                estado="error_build",
                detalle="Falló mkdocs build",
                duracion=round(time.time() - started, 1),
            )
            shutil.rmtree(build_dir, ignore_errors=True)
            return False

        if not swap_site(build_dir):
            write_status(
                estado="error_publicacion",
                detalle="No se pudo intercambiar site/",
                duracion=round(time.time() - started, 1),
            )
            return False

        prune_builds()
        if ERROR_FILE.exists():
            ERROR_FILE.unlink()
        duration = round(time.time() - started, 1)
        log.info(
            "Publicación correcta en %.1f s; sitio actualizado en %s",
            duration,
            SITE_DIR,
        )
        _write_last_snapshot(current_snapshot)
        write_status(estado="publicado", detalle="Sitio actualizado", duracion=duration)
        return True
    finally:
        release_lock()


def watch(validate: bool = True, interval: float = DEFAULT_INTERVAL, debounce: float = DEFAULT_DEBOUNCE) -> None:
    configure_logging()
    log.info("Publicador iniciado; vigilando content/, docs/, hooks/ y configuración")
    baseline = snapshot()
    last_snapshot = _read_last_snapshot()
    if (SITE_DIR / "index.html").is_file() and last_snapshot == baseline:
        log.info("Sitio ya actualizado; no se requiere reconstruccion inicial")
    else:
        if not publish(validate=validate):
            log.warning("La publicación inicial no se completó; se reintentará al detectar cambios")

    # Si algo cambió mientras se construía, la próxima comparación lo detecta.
    last = baseline
    changed_at: float | None = None
    while True:
        try:
            time.sleep(interval)
            current = snapshot()
            if current != last:
                last = current
                changed_at = time.monotonic()
                log.info("Cambios detectados; esperando %s s de estabilidad", debounce)
                continue
            if changed_at is not None and (time.monotonic() - changed_at) >= debounce:
                changed_at = None
                log.info("Contenido estable; iniciando publicación")
                if not publish(validate=validate):
                    log.warning("Publicación no realizada; se mantiene la versión anterior")
        except KeyboardInterrupt:
            log.info("Publicador detenido")
            return


def main() -> int:
    if not acquire_instance_lock():
        configure_logging()
        log.warning("Ya hay un publicador en ejecucion (PID duplicado); se omite esta instancia")
        return 0
    try:
        parser = argparse.ArgumentParser(description="Publica automáticamente el sitio LUDATAM.")
        parser.add_argument("--once", action="store_true", help="validar, construir y publicar una vez")
        parser.add_argument("--no-validate", action="store_true", help="omitir la validación previa")
        parser.add_argument("--interval", type=float, default=DEFAULT_INTERVAL, help="segundos entre sondeos")
        parser.add_argument("--debounce", type=float, default=DEFAULT_DEBOUNCE, help="segundos de calma antes de construir")
        args = parser.parse_args()

        if args.once:
            return 0 if publish(validate=not args.no_validate) else 1
        watch(validate=not args.no_validate, interval=args.interval, debounce=args.debounce)
    finally:
        release_instance_lock()
    return 0


if __name__ == "__main__":
    sys.exit(main())
