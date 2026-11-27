# -*- coding: utf-8 -*-
"""LUDATAM - Pruebas de la FASE 8.

Verifies the academic-compliance fixes:
  * cronograma (programacion.md) con día, horario, lugar, participantes y tipo;
  * campos de juegos (imagen, equipo creador, institución, enlaces);
  * fotografía de participantes;
  * video incrustable de conferencias;
  * registro de la edición 0 (ed-2025) y archivo de ediciones por año;
  * distinción visual entre edición confirmada, pendiente y contenido de demostración.

Uso: python scripts/test_phase8.py
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parent.parent
SITE = BASE / "site"
DOCS = BASE / "docs"
CONTENT = BASE / "content"

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(condition), detail))
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" - {detail}" if detail and not condition else ""))


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def meta(path: Path) -> dict:
    text = read(path)
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if not m:
        return {}
    return yaml.safe_load(m.group(1)) or {}


def build() -> None:
    print("=" * 70)
    print("LUDATAM - PRUEBAS FASE 8")
    print("=" * 70)
    print("\n[1] Build limpio de MkDocs")
    result = subprocess.run(
        [sys.executable, "-m", "mkdocs", "build", "-f", "mkdocs.yml", "--clean"],
        cwd=BASE,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    check("Build limpio sin errores", result.returncode == 0, (result.stderr or result.stdout).strip()[-300:])


def test_editions() -> None:
    print("\n[2] Ediciones: 2025 y 2027")
    ed2025 = meta(CONTENT / "ediciones" / "ed-2025.md")
    check("Existe ed-2025 con año 2025", ed2025.get("year") == 2025)
    check("ed-2025 marcada como realizada", ed2025.get("status") == "realizada")
    check("ed-2025 no declara fecha inventada", not ed2025.get("date"))
    check("ed-2025 confirmada (sin provisional)", not ed2025.get("provisional"))
    check("ed-2025 menciona UNQ", "Universidad Nacional de Quilmes" in read(CONTENT / "ediciones" / "ed-2025.md"))

    ed2027 = meta(CONTENT / "ediciones" / "ed-2027.md")
    check("ed-2027 prevista para junio 2027", "junio de 2027" in read(CONTENT / "ediciones" / "ed-2027.md").lower())
    check("ed-2027 marcada como provisional", ed2027.get("provisional") is True)
    check("ed-2027 en estado pendiente (no demostración)", ed2027.get("estado_editorial") == "pendiente" and ed2027.get("demo") is not True)

    html = read(SITE / "ediciones" / "index.html")
    check("Archivo de ediciones publicado", "Archivo de ediciones" in html)
    check("Archivo lista ed-2025", "LUDATAM 2025" in html or "Edición 0" in html)
    check("Archivo lista ed-2027", "LUDATAM 2027" in html)
    check("Archivo con filtro por año", 'data-filter="year"' in html)
    check("Archivo con filtro por estado", 'data-filter="status"' in html)

    html_prev = read(SITE / "proxima-edicion" / "index.html")
    check("Próxima edición sigue mostrando ed-2027", "LUDATAM 2027" in html_prev)


def test_schedule() -> None:
    print("\n[3] Cronograma (Programación)")
    html = read(SITE / "programacion" / "index.html")
    check("Página de programación publicada", 'class="ludatam-catalog ludatam-schedule"' in html)
    # El cronograma solo incluye actividades públicas con fecha asignada:
    # las seis actividades verificadas de la Edición Cero (act-006..act-011).
    check("6 sesiones renderizadas", html.count('class="ludatam-card ludatam-session"') == 6)
    check("Cada sesión muestra el día", html.count('class="ludatam-day"') == 6)
    check("Día del encuentro presente", "viernes" in html and "junio" in html and "2025" in html)
    check("Sesiones en orden cronológico", html.find("09:00") < html.find("10:00") < html.find("14:00") < html.find("16:00") < html.find("18:00"))
    check("Sesiones enlazan con sus fichas", "../actividades/act-006/" in html and "../actividades/act-011/" in html)
    check("Sesiones muestran participantes enlazados", "../participantes/part-002/" in html)
    check("Filtro por edición en el cronograma", 'data-filter="edition"' in html)
    check("Filtro por tipo en el cronograma", 'data-filter="type"' in html)
    check("Buscador en el cronograma", 'class="ludatam-search"' in html)
    check("Contador del cronograma", 'class="ludatam-count"' in html)
    check("Estado vacío presente", 'class="ludatam-empty"' in html)
    check("Cronograma sin marcas de demostración", 'ludatam-card__flag--demo' not in html)
    check("Sin sesiones ficticias de 2027", "octubre" not in html)
    check("Sin '15 de junio' presentado como fecha oficial", "15 de junio" not in html)

    body = dict(meta(CONTENT / "actividades" / "act-001.md"))
    check("act-001 tiene fecha de programación", body.get("schedule_date") == "2027-10-09")
    check("act-001 tiene horario de inicio y fin", body.get("start_time") and body.get("end_time"))
    check("act-001 declara lugar", bool(body.get("venue")))


def test_game_fields() -> None:
    print("\n[4] Fichas de juegos: campos completos")
    config = (BASE / "admin" / "config.yml").read_text(encoding="utf-8")
    for widget in ("image", "creator", "institution", "links"):
        check(f"Decap tiene widget '{widget}' para juegos",
              re.search(rf"name:\s*{widget}\b", config) is not None)

    # game-002 es un registro confirmado con equipo e institución verificados.
    html = read(SITE / "juegos" / "game-002" / "index.html")
    check("Ficha muestra el tipo/categoría", "Tipo/Categoría" in html)
    check("Ficha muestra el equipo creador", "Equipo creador" in html and "PEU Entramados Rurales Bonaerenses" in html)
    check("Ficha muestra la institución", "Institución/Colectivo" in html and "Universidad Nacional de Quilmes" in html)

    # game-004 es la demostración pública: conserva imagen y distintivo demo.
    demo_html = read(SITE / "juegos" / "game-004" / "index.html")
    check("Ficha renderiza la imagen del juego", "hero-ludatam.svg" in demo_html)
    check("Imagen publicada en el sitio", (SITE / "assets" / "images" / "hero-ludatam.svg").is_file())

    catalog = read(SITE / "catalogo-juegos" / "index.html")
    check("Tarjeta del catálogo muestra la imagen", 'class="ludatam-card__media"' in catalog)
    check("Tarjeta marca demostración", 'ludatam-card__flag--demo' in catalog)
    check("Catálogo no lista el registro oculto game-001", "game-001" not in catalog)


def test_participants() -> None:
    print("\n[5] Participantes: fotografía y datos")
    config = (BASE / "admin" / "config.yml").read_text(encoding="utf-8")
    check("Decap tiene widget photo para participantes",
          re.search(r"name:\s*photo\b", config) is not None)

    body = meta(CONTENT / "participantes" / "part-001.md")
    check("part-001 conserva su fotografía en el archivo", bool(body.get("photo")))
    check("Foto publicada", (DOCS / body["photo"].lstrip("/")).is_file() or (SITE / body["photo"].lstrip("/")).is_file())
    hidden_html = read(SITE / "participantes" / "part-001" / "index.html")
    check("Ficha oculta no renderiza la fotografía", "demo-avatar.svg" not in hidden_html)

    html = read(SITE / "participantes" / "part-002" / "index.html")
    check("Ficha muestra afiliación verificada", "ITBA" in html)
    check("Ficha enlaza actividades", "../actividades/act-006/" in html)
    conf_html = read(SITE / "participantes" / "part-004" / "index.html")
    check("Ficha enlaza conferencias", "../conferencias/conf-002/" in conf_html)


def test_conference_video() -> None:
    print("\n[6] Conferencias y video")
    config = (BASE / "admin" / "config.yml").read_text(encoding="utf-8")
    check("Decap tiene widget video_url", re.search(r"name:\s*video_url\b", config) is not None)

    body = meta(CONTENT / "conferencias" / "conf-001.md")
    check("conf-001 conserva la URL de video en el archivo", bool(body.get("video_url")))
    hidden_html = read(SITE / "conferencias" / "conf-001" / "index.html")
    check("Ficha oculta no incrusta el video", "youtube.com/embed/aqz-KE-bpKQ" not in hidden_html)

    spec = importlib.util.spec_from_file_location("ludatam_hook", BASE / "hooks" / "ludatam.py")
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    check("URL de YouTube se incrusta", "youtube.com/embed/" in hook._video_embed("https://www.youtube.com/watch?v=aqz-KE-bpKQ"))
    check("Enlace corto de YouTube se incrusta", "youtube.com/embed/" in hook._video_embed("https://youtu.be/aqz-KE-bpKQ"))
    check("URL de Vimeo se incrusta", "player.vimeo.com/video/" in hook._video_embed("https://vimeo.com/76979871"))
    external = hook._video_embed("https://example.com/grabacion")
    check("URL desconocida se muestra como enlace externo", "Ver video en un sitio externo" in external and "iframe" not in external)


def test_demo_labels() -> None:
    print("\n[7] Distinción confirmado / demostración")
    demo_files = [
        "juegos/game-001.md", "participantes/part-001.md",
        "actividades/act-001.md", "actividades/act-002.md", "actividades/act-003.md",
        "actividades/act-004.md", "actividades/act-005.md", "conferencias/conf-001.md",
        "novedades/news-001.md",
    ]
    for rel in demo_files:
        body = meta(CONTENT / rel)
        check(f"{rel} marcado como demostración", body.get("demo") is True)

    html = read(SITE / "juegos" / "game-001" / "index.html")
    check("Ficha demo muestra distintivo de demostración",
          'ludatam-hero__flag--demo' in html or 'ludatam-notice--demo' in html)
    html = read(SITE / "ediciones" / "ed-2025" / "index.html")
    check("Ficha ed-2025 NO muestra distintivo de demostración", "DEMOSTRACIÓN" not in html.upper().replace("DEMO", "DEMO") and "ludatam-card__flag--demo" not in html)
    check("Ficha ed-2025 no muestra aviso de provisional", "ludatam-notice" not in html)


def test_local_persistence() -> None:
    print("\n[8] Nuevas capacidades CMS no tocaron arquitectura")
    config = (BASE / "admin" / "config.yml").read_text(encoding="utf-8")
    check("Decap mantiene backend git-gateway", "name: git-gateway" in config)
    check("Decap mantiene local_backend", "local_backend:" in config)
    check("Decap sigue en español", re.search(r"^locale:\s*es\b", config, re.M) is not None)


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
    build()
    test_editions()
    test_schedule()
    test_game_fields()
    test_participants()
    test_conference_video()
    test_demo_labels()
    test_local_persistence()
    return summarize()


if __name__ == "__main__":
    sys.exit(main())
