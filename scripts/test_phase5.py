# -*- coding: utf-8 -*-
"""LUDATAM - Pruebas integrales de la FASE 5.

Ejecuta un build limpio y verifica navegación, enlaces, búsqueda, relaciones,
filtros, assets, panel Decap y validación de contenidos.

Uso: python scripts/test_phase5.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

import yaml

BASE = Path(__file__).resolve().parent.parent
SITE = BASE / "site"
DOCS = BASE / "docs"

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(condition), detail))
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" - {detail}" if detail and not condition else ""))


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def build() -> subprocess.CompletedProcess:
    print("=" * 70)
    print("LUDATAM - PRUEBAS INTEGRALES FASE 5")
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
    output = (result.stdout or "") + (result.stderr or "")
    clean_output = re.sub(r"\x1b\[[0-9;]*m", "", output)
    check("Build de MkDocs sin errores", result.returncode == 0,
          f"código {result.returncode}")
    warnings = [
        line for line in clean_output.splitlines()
        if re.search(r"\b(WARNING|ERROR)\s+-", line)
    ]
    check("Build sin advertencias de MkDocs", not warnings,
          "; ".join(warnings[:3]))
    return result


def test_pages() -> None:
    print("\n[2] Páginas generadas")
    expected = [
        "index.html",
        "presentacion/index.html",
        "ediciones-anteriores/index.html",
        "proxima-edicion/index.html",
        "catalogo-juegos/index.html",
        "actividades/index.html",
        "participantes/index.html",
        "conferencias/index.html",
        "novedades/index.html",
        "contacto/index.html",
        "ediciones/ed-2027/index.html",
        "juegos/game-001/index.html",
        "participantes/part-001/index.html",
        "actividades/act-001/index.html",
        "conferencias/conf-001/index.html",
        "novedades/news-001/index.html",
    ]
    missing = [item for item in expected if not (SITE / item).is_file()]
    check("Todas las páginas esperadas existen", not missing, ", ".join(missing))

    html_pages = list(SITE.rglob("*.html"))
    check("Cantidad de páginas HTML", len(html_pages) >= len(expected) + 1,
          f"{len(html_pages)} encontradas")

    no_title = [str(p.relative_to(SITE)) for p in html_pages if "<title" not in read(p)]
    check("Todas las páginas tienen título", not no_title, ", ".join(no_title[:3]))

    no_viewport = [
        str(p.relative_to(SITE)) for p in html_pages
        if 'name="viewport"' not in read(p)
    ]
    check("Todas las páginas declaran viewport responsive",
          not no_viewport, ", ".join(no_viewport[:3]))


def test_links() -> None:
    print("\n[3] Navegación y enlaces internos")
    broken: list[tuple[str, str]] = []
    checked = 0

    for html_file in SITE.rglob("*.html"):
        html = read(html_file)
        for match in re.finditer(r'<a\b[^>]*\bhref="([^"]+)"', html, re.I):
            href = match.group(1).strip()
            if not href or href.startswith((
                "http://", "https://", "mailto:", "tel:", "#", "javascript:", "data:",
            )):
                continue
            if href.endswith((
                ".css", ".js", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico",
                ".woff", ".woff2", ".ttf", ".map", ".json", ".xml", ".gz", ".pdf",
            )):
                continue

            checked += 1
            clean = unquote(href.split("#")[0].split("?")[0])
            if not clean:
                continue

            if clean.startswith("/"):
                target = SITE / clean.lstrip("/")
            else:
                target = html_file.parent / clean
            target = Path(str(target))

            if target.is_file():
                continue
            if target.is_dir() and (target / "index.html").is_file():
                continue
            if not clean.endswith("/") and Path(str(target) + ".html").is_file():
                continue
            if clean in (".", "./", "..", "../"):
                resolved = (html_file.parent / clean).resolve()
                if (resolved / "index.html").is_file() or resolved == SITE.resolve():
                    continue
            broken.append((str(html_file.relative_to(SITE)), href))

    check("Enlaces internos sin destinos rotos", not broken,
          f"{len(broken)} rotos de {checked}: {broken[:3]}")
    check("Cantidad de enlaces internos revisados", checked >= 60, f"{checked}")

    docs_links = []
    for html_file in SITE.rglob("*.html"):
        if 'href="docs/' in read(html_file) or "href='docs/" in read(html_file):
            docs_links.append(str(html_file.relative_to(SITE)))
    check("No quedan enlaces a rutas internas 'docs/'", not docs_links,
          ", ".join(docs_links[:3]))


def test_search() -> None:
    print("\n[4] Búsqueda del sitio")
    index_path = SITE / "search" / "search_index.json"
    check("Índice de búsqueda generado", index_path.is_file())
    if not index_path.is_file():
        return
    try:
        data = json.loads(read(index_path))
    except json.JSONDecodeError as exc:
        check("Índice de búsqueda es JSON válido", False, str(exc))
        return
    check("Índice de búsqueda es JSON válido", True)
    docs = data.get("docs", [])
    locations = {doc.get("location", "").strip("/") for doc in docs}
    check("El índice contiene varias páginas", len(docs) >= 17, f"{len(docs)} documentos")
    for required in (
        "catalogo-juegos", "actividades", "participantes", "conferencias",
        "novedades", "juegos/game-001", "ediciones/ed-2027",
    ):
        check(f"Búsqueda indexa '{required}'", required in locations)


def test_relations() -> None:
    print("\n[5] Relaciones entre entidades")
    # Solo los registros públicos generan bloque de datos y relaciones. Los
    # registros no verificados (game-001, act-001, part-001) muestran el aviso
    # de no publicación y no exponen datos ni vínculos.
    cases = {
        "juegos/game-002/index.html": ["ediciones/ed-2025/"],
        "actividades/act-006/index.html": [
            "ediciones/ed-2025/", "participantes/part-002/", "participantes/part-003/",
        ],
        "conferencias/conf-002/index.html": ["ediciones/ed-2025/"],
        "novedades/news-002/index.html": ["ediciones/ed-2025/"],
        "participantes/part-002/index.html": ["actividades/act-006/"],
        "ediciones/ed-2025/index.html": [
            "juegos/game-002/", "actividades/act-006/",
            "conferencias/conf-002/", "novedades/news-002/",
        ],
    }
    for page, targets in cases.items():
        html = read(SITE / page)
        check(f"{page}: bloque de relaciones", "ludatam-relations" in html)
        check(f"{page}: bloque de datos", "ludatam-facts" in html)
        missing = [target for target in targets if target not in html]
        check(f"{page}: enlaces de relación", not missing, ", ".join(missing))



def test_catalogs() -> None:
    print("\n[6] Catálogos y filtros funcionales")
    catalogs = {
        "catalogo-juegos/index.html": "data-edition",
        "actividades/index.html": "data-type",
        "participantes/index.html": "data-country",
        "conferencias/index.html": "data-edition",
        "novedades/index.html": "data-category",
        "proxima-edicion/index.html": "data-year",
    }
    for page, attribute in catalogs.items():
        html = read(SITE / page)
        check(f"{page}: catálogo generado", "ludatam-catalog" in html)
        check(f"{page}: controles de filtro", 'class="ludatam-filter"' in html)
        check(f"{page}: buscador", 'class="ludatam-search"' in html)
        check(f"{page}: botón limpiar", 'class="ludatam-reset"' in html)
        check(f"{page}: tarjetas con datos", "ludatam-card" in html and attribute in html)
        check(f"{page}: contador de resultados", 'class="ludatam-count"' in html)

    js = read(DOCS / "assets" / "js" / "ludatam.js")
    check("Filtros combinables (AND)", "active.every" in js)
    check("Filtros ocultan tarjetas no coincidentes", "card.hidden = !matches" in js)
    check("Buscador sin acentos/mayúsculas", "normalize(" in js and "NFD" in js)
    check("Botón de limpieza restaura filtros", "control.value = ''" in js)
    check("Manejo de imágenes inexistentes", "ludatam-img-missing" in js)
    check("Fallback cubre imágenes fallidas antes del listener",
          "img.complete && img.naturalWidth === 0" in js)
    check("Tarjetas identifican contenido provisional",
          "Contenido provisional" in read(SITE / "catalogo-juegos" / "index.html"))


def test_assets() -> None:
    print("\n[7] Identidad visual y assets")
    css = SITE / "assets" / "css" / "ludatam.css"
    js = SITE / "assets" / "js" / "ludatam.js"
    css_modules = sorted((SITE / "assets" / "css" / "ludatam").glob("*.css")) if (SITE / "assets" / "css" / "ludatam").is_dir() else []
    check("CSS personalizado publicado", css.is_file() and (css.stat().st_size > 1000 or bool(css_modules)))
    check("JS de filtros publicado", js.is_file() and js.stat().st_size > 1000)

    index_html = read(SITE / "index.html")
    check("CSS referenciado en el HTML", "assets/css/ludatam.css" in index_html)
    check("JS referenciado en el HTML", "assets/js/ludatam.js" in index_html)

    if css.is_file():
        css_text = read(css)
        for module in sorted((SITE / "assets" / "css" / "ludatam").glob("*.css")):
            css_text += "\n" + read(module)
        check("CSS sin error '@keyframe'", "@keyframe " not in css_text)
        check("CSS con grilla responsive", "grid-template-columns" in css_text)
        check("CSS con estilos de impresión de imagen faltante",
              ".ludatam-img-missing" in css_text)


def test_admin() -> None:
    print("\n[8] Panel Decap CMS")
    admin_index = SITE / "admin" / "index.html"
    admin_config = SITE / "admin" / "config.yml"
    decap_entry = SITE / "admin" / "dist" / "decap-cms.js"

    check("Panel /admin/index.html publicado", admin_index.is_file())
    check("Configuración /admin/config.yml publicada", admin_config.is_file())
    check("Bundle local de Decap publicado",
          decap_entry.is_file() and decap_entry.stat().st_size > 1_000_000)

    if admin_index.is_file():
        admin_html = read(admin_index)
        check("El panel carga el bundle local", "dist/decap-cms.js" in admin_html)
        check("El panel no usa CDN externo", "unpkg.com" not in admin_html
              and "cdn." not in admin_html)

    if not admin_config.is_file():
        return

    config_text = read(admin_config)
    top_keys = []
    for line in config_text.splitlines():
        if line and not line[0].isspace() and not line.startswith("#") and ":" in line:
            top_keys.append(line.split(":", 1)[0].strip())
    duplicated = sorted({key for key in top_keys if top_keys.count(key) > 1})
    check("Configuración Decap sin claves duplicadas", not duplicated,
          ", ".join(duplicated))

    try:
        config = yaml.safe_load(config_text)
    except yaml.YAMLError as exc:
        check("Configuración Decap es YAML válido", False, str(exc))
        return
    check("Configuración Decap es YAML válido", True)

    check("Backend local configurado",
          isinstance(config.get("local_backend"), dict) or
          config.get("local_backend") is True or
          config.get("backend", {}).get("name") == "proxy")
    check("Media folder dentro de docs",
          str(config.get("media_folder", "")).replace("\\", "/").startswith("docs/"))
    check("Public folder local", str(config.get("public_folder", "")).startswith("/"))

    collections = {item.get("name"): item for item in config.get("collections", [])}
    expected = {"ediciones", "juegos", "participantes", "actividades",
                "conferencias", "novedades"}
    check("Seis colecciones configuradas", set(collections) == expected,
          ", ".join(sorted(collections)))

    for name, collection in collections.items():
        fields = collection.get("fields", [])
        field_names = {field.get("name") for field in fields}
        check(f"Colección '{name}': campo body", "body" in field_names)
        check(f"Colección '{name}': identificador visible", 
              any(field.get("name", "").endswith("_id") and
                  field.get("widget") == "string" for field in fields))
        check(f"Colección '{name}': slug por identificador",
              "_id" in str(collection.get("slug", "")))

    relation_widgets = [
        field for collection in collections.values()
        for field in collection.get("fields", [])
        if field.get("widget") == "relation"
    ]
    check("Relaciones declaradas con widget relation", len(relation_widgets) >= 5,
          f"{len(relation_widgets)}")


def test_content_validation() -> None:
    print("\n[9] Validación de contenidos")
    result = subprocess.run(
        [sys.executable, "scripts/validate_contents.py"],
        cwd=BASE,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = (result.stdout or "") + (result.stderr or "")
    check("Validador de contenidos sin errores", result.returncode == 0,
          output.strip().splitlines()[-1] if output.strip() else "")


def test_sitemap_and_media() -> None:
    print("\n[10] Sitemap y multimedia")
    sitemap = SITE / "sitemap.xml"
    check("Sitemap generado", sitemap.is_file())
    if sitemap.is_file():
        sitemap_text = read(sitemap)
        urls = re.findall(r"<url>", sitemap_text)
        check("Sitemap con URLs", len(urls) >= 16, f"{len(urls)} entradas")
        check("Sitemap incluye catálogo", "catalogo-juegos" in sitemap_text)

    images = DOCS / "assets" / "images"
    check("Carpeta local de imágenes existe", images.is_dir())

    empty_src = []
    for html_file in SITE.rglob("*.html"):
        if re.search(r'<img\b[^>]*\bsrc=""', read(html_file), re.I):
            empty_src.append(str(html_file.relative_to(SITE)))
    check("Sin imágenes con src vacío", not empty_src, ", ".join(empty_src[:3]))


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
    test_pages()
    test_links()
    test_search()
    test_relations()
    test_catalogs()
    test_assets()
    test_admin()
    test_content_validation()
    test_sitemap_and_media()
    return summarize()


if __name__ == "__main__":
    sys.exit(main())
