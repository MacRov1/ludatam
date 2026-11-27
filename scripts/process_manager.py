#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LUDATAM - Gestor de procesos de administracion local.

Garantiza un unico proceso responsable de cada servicio (publicador, sitio,
Decap CMS y gateway FastAPI), detecta duplicados, evita procesos huerfanos al
cerrar y centraliza el arranque/parada mediante start-admin.cmd.

Uso:
    python scripts/process_manager.py run      # arranca y supervisa los servicios
    python scripts/process_manager.py stop     # detiene todos los servicios
    python scripts/process_manager.py status   # muestra procesos detectados
"""

from __future__ import annotations

import atexit
import ctypes
import json
import os
import signal
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PUBLISH_DIR = ROOT / ".publish"
INSTANCE_LOCK = PUBLISH_DIR / "admin.lock"
PORTS = (8000, 8001, 8081)

SERVICES = [
    {
        "name": "publicador",
        "markers": ("publish_site.py",),
        "port": None,
        "command": None,  # se resuelve con sys.executable
    },
    {
        "name": "sitio",
        "markers": ("serve_site.py",),
        "port": 8001,
        "command": None,
    },
    {
        "name": "decap",
        "markers": ("decap-server",),
        "port": 8081,
        "command": None,
    },
    {
        "name": "gateway",
        "markers": ("admin_gateway", "admin_gateway:app"),
        "port": 8000,
        "command": None,
    },
]


def _service_commands() -> dict[str, list[str]]:
    python = sys.executable
    npx = _which("npx") or "npx"
    return {
        "publicador": [python, "scripts/publish_site.py"],
        "sitio": [python, "scripts/serve_site.py", "--host", "127.0.0.1", "--port", "8001"],
        "decap": [npx, "decap-server"],
        "gateway": [python, "-m", "uvicorn", "backend.admin_gateway:app", "--host", "127.0.0.1", "--port", "8000"],
    }


def _which(name: str) -> str | None:
    import shutil

    return shutil.which(name)


# ---------------------------------------------------------------------------
# Procesos
# ---------------------------------------------------------------------------


def _run_powershell_json(script: str) -> list[dict]:
    try:
        completed = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                script,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    text = (completed.stdout or "").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    return []


def list_processes() -> list[dict]:
    script = (
        "Get-CimInstance Win32_Process | "
        "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"
    )
    rows = _run_powershell_json(script)
    result = []
    for row in rows:
        pid = row.get("ProcessId")
        if pid is None:
            continue
        result.append(
            {
                "pid": int(pid),
                "name": str(row.get("Name") or ""),
                "command_line": str(row.get("CommandLine") or ""),
            }
        )
    return result


def _process_alive(pid: int) -> bool:
    if pid <= 0:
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


def classify_services(processes: list[dict]) -> dict[str, list[dict]]:
    classified: dict[str, list[dict]] = {service["name"]: [] for service in SERVICES}
    for proc in processes:
        if proc["name"].lower() in ("powershell.exe", "cmd.exe"):
            continue
        cmd = proc["command_line"].lower()
        for service in SERVICES:
            if service["name"] == "decap" and "npx-cli" in cmd:
                continue
            if any(marker.lower() in cmd for marker in service["markers"]):
                classified[service["name"]].append(proc)
    return classified


def listening_pids(ports: tuple[int, ...] = PORTS) -> dict[int, list[int]]:
    result = {port: [] for port in ports}
    try:
        completed = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return result
    wanted = {str(port) for port in ports}
    for line in (completed.stdout or "").splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        local = parts[1]
        state = parts[3].upper()
        pid_text = parts[4]
        if state != "LISTENING":
            continue
        # local tiene forma 127.0.0.1:8000 o [::]:8000
        if ":" not in local:
            continue
        port = local.rsplit(":", 1)[-1]
        if port not in wanted:
            continue
        try:
            pid = int(pid_text)
        except ValueError:
            continue
        result[int(port)].append(pid)
    return result


def kill_pid(pid: int) -> None:
    if pid <= 0 or pid == os.getpid():
        return
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass


def kill_all_services() -> None:
    processes = list_processes()
    classified = classify_services(processes)
    pids: set[int] = set()
    for service in SERVICES:
        for proc in classified[service["name"]]:
            pids.add(proc["pid"])
    for port_pids in listening_pids().values():
        pids.update(port_pids)
    for pid in pids:
        kill_pid(pid)
    # dar tiempo a que liberen puertos
    for _ in range(20):
        if not any(listening_pids().values()) and not _remaining_service_pids():
            break
        time.sleep(0.25)


def _remaining_service_pids() -> list[int]:
    classified = classify_services(list_processes())
    pids = []
    for service in SERVICES:
        pids.extend(proc["pid"] for proc in classified[service["name"]])
    return pids


# ---------------------------------------------------------------------------
# Instancia unica del gestor
# ---------------------------------------------------------------------------


def _lock_owner_alive() -> bool:
    try:
        pid = int(INSTANCE_LOCK.read_text(encoding="ascii", errors="ignore").strip())
    except (OSError, ValueError):
        return False
    return _process_alive(pid)


def acquire_instance_lock() -> bool:
    PUBLISH_DIR.mkdir(parents=True, exist_ok=True)
    if INSTANCE_LOCK.exists():
        try:
            pid = int(INSTANCE_LOCK.read_text(encoding="ascii", errors="ignore").strip())
        except (OSError, ValueError):
            pid = 0
        if pid and pid != os.getpid() and _process_alive(pid):
            return False
        try:
            INSTANCE_LOCK.unlink()
        except OSError:
            pass
    try:
        INSTANCE_LOCK.write_text(str(os.getpid()), encoding="ascii")
        return True
    except OSError:
        return False


def release_instance_lock() -> None:
    try:
        if INSTANCE_LOCK.exists():
            pid = int(INSTANCE_LOCK.read_text(encoding="ascii", errors="ignore").strip())
            if pid == os.getpid():
                INSTANCE_LOCK.unlink()
    except (OSError, ValueError):
        pass


# ---------------------------------------------------------------------------
# Job Object para evitar huerfanos
# ---------------------------------------------------------------------------


def _create_job_object():
    try:
        kernel32 = ctypes.windll.kernel32
        job = kernel32.CreateJobObjectW(None, None)
        if not job:
            return None

        class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_uint64),
                ("WriteOperationCount", ctypes.c_uint64),
                ("OtherOperationCount", ctypes.c_uint64),
                ("ReadTransferCount", ctypes.c_uint64),
                ("WriteTransferCount", ctypes.c_uint64),
                ("OtherTransferCount", ctypes.c_uint64),
            ]

        class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
        JobObjectExtendedLimitInformation = 9
        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        ok = kernel32.SetInformationJobObject(
            job,
            JobObjectExtendedLimitInformation,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        if not ok:
            kernel32.CloseHandle(job)
            return None
        return job
    except Exception:
        return None


def _assign_to_job(job, process: subprocess.Popen) -> None:
    if job is None or process is None:
        return
    try:
        ctypes.windll.kernel32.AssignProcessToJobObject(job, int(process._handle))
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Comandos
# ---------------------------------------------------------------------------


def print_status() -> None:
    processes = list_processes()
    classified = classify_services(processes)
    ports = listening_pids()
    print("Procesos de servicios detectados:")
    for service in SERVICES:
        items = classified[service["name"]]
        print(f"  {service['name']}: {len(items)}")
        for proc in items:
            print(f"    PID {proc['pid']}: {proc['command_line']}")
    print("Puertos en escucha:")
    for port in PORTS:
        print(f"  {port}: {ports.get(port, [])}")


def cmd_status() -> int:
    print_status()
    classified = classify_services(list_processes())
    duplicates = any(len(items) > 1 for items in classified.values())
    return 1 if duplicates else 0


def cmd_stop() -> int:
    # Detener primero el gestor activo para que no reinicie los servicios.
    try:
        pid = int(INSTANCE_LOCK.read_text(encoding="ascii", errors="ignore").strip())
        if pid and pid != os.getpid() and _process_alive(pid):
            kill_pid(pid)
            time.sleep(1)
    except (OSError, ValueError):
        pass
    kill_all_services()
    release_instance_lock()
    print("Servicios detenidos.")
    return 0


def cmd_run() -> int:
    if not acquire_instance_lock():
        print("El gestor de procesos ya esta en ejecucion; se omite esta instancia.")
        return 0

    atexit.register(release_instance_lock)
    atexit.register(kill_all_services)

    def _signal_handler(signum, frame):
        kill_all_services()
        release_instance_lock()
        sys.exit(0)

    try:
        signal.signal(signal.SIGINT, _signal_handler)
        signal.signal(signal.SIGTERM, _signal_handler)
    except (OSError, ValueError):
        pass

    # Limpiar duplicados/huerfanos previos.
    kill_all_services()
    time.sleep(0.5)

    commands = _service_commands()
    job = _create_job_object()
    started: list[tuple[str, subprocess.Popen]] = []

    for service in SERVICES:
        name = service["name"]
        cmd = commands[name]
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT),
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            )
        except OSError as exc:
            print(f"No se pudo iniciar {name}: {exc}")
            kill_all_services()
            release_instance_lock()
            return 1
        _assign_to_job(job, proc)
        started.append((name, proc))
        print(f"{name} iniciado (PID {proc.pid})")
        time.sleep(0.5)

    print("Gestor activo. Ctrl+C para detener todos los servicios.")

    # Supervision simple: si un servicio cae, se reinicia una vez.
    restart_attempts = {name: 0 for name, _ in started}
    processes = {name: proc for name, proc in started}
    try:
        while True:
            for name, proc in list(processes.items()):
                code = proc.poll()
                if code is None:
                    continue
                if restart_attempts[name] < 1:
                    restart_attempts[name] += 1
                    print(f"{name} termino (codigo {code}); reintentando...")
                    cmd = commands[name]
                    new_proc = subprocess.Popen(
                        cmd,
                        cwd=str(ROOT),
                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
                    )
                    _assign_to_job(job, new_proc)
                    processes[name] = new_proc
                    print(f"{name} reiniciado (PID {new_proc.pid})")
                else:
                    print(f"{name} termino (codigo {code}); no se reintenta mas.")
                    # Si cae el gateway o el sitio, detener todo.
                    if name in ("gateway", "sitio"):
                        raise KeyboardInterrupt
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        kill_all_services()
        release_instance_lock()
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        command = "run"
    else:
        command = sys.argv[1].lower()
    if command == "run":
        return cmd_run()
    if command == "stop":
        return cmd_stop()
    if command in ("status", "check"):
        return cmd_status()
    print(f"Comando desconocido: {command}")
    print("Uso: run | stop | status")
    return 2


if __name__ == "__main__":
    sys.exit(main())
