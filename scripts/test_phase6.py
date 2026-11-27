# -*- coding: utf-8 -*-
"""LUDATAM - Pruebas de la FASE 6.

Verifica el rediseño visual y la españolización:
  * configuración en español y plantillas personalizadas;
  * navegación superior horizontal con desplegables;
  * ocultamiento del sidebar lateral en escritorio;
  * héroes de página, pie institucional y 404 en español;
  * panel Decap en español;
  * ausencia de dependencias externas en el CSS/JS propio.

Uso: python scripts/test_phase6.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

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


def build() -> None:
    print("=" * 70)
    print("LUDATAM - PRUEBAS FASE 6")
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


def test_configuration() -> None:
    print("\n[2] Configuración en español")
    mkdocs_yml = read(BASE / "mkdocs.yml")
    check("Idioma del tema en español", re.search(r"language:\s*es\b", mkdocs_yml) is not None)
    check("Buscador con índice en español", "lang: es" in mkdocs_yml)
    check("Directorio de plantillas personalizadas", re.search(r"custom_dir:\s*theme_overrides", mkdocs_yml) is not None)
    check("Extensión admonition habilitada", re.search(r"^\s*-\s*admonition", mkdocs_yml, re.M) is not None)
    for item in ("Inicio", "LUDATAM", "Ediciones", "Juegos", "Actividades", "Participantes", "Conferencias", "Novedades"):
        check(f"Navegación incluye «{item}»", re.search(rf"^\s*-\s*{re.escape(item)}:", mkdocs_yml, re.M) is not None)
    check("Sin navigation.tabs heredado", "navigation.tabs" not in mkdocs_yml)


def test_top_navigation() -> None:
    print("\n[3] Navegación superior horizontal")
    index_html = read(SITE / "index.html")
    check("Cabecera personalizada publicada", 'class="md-header ludatam-header"' in index_html)
    check("Marca LUDATAM en la cabecera", 'class="ludatam-brand"' in index_html)
    check("Navegación horizontal publicada", 'class="ludatam-nav"' in index_html)
    check("Menú desplegable para LUDATAM", 'aria-haspopup="true"' in index_html)
    check("Menú desplegable para Ediciones", 'class="ludatam-nav__submenu"' in index_html)
    for item in ("Inicio", "LUDATAM", "Ediciones", "Juegos", "Actividades", "Participantes", "Conferencias", "Novedades"):
        check(f"Cabecera incluye «{item}»", item in index_html)
    check("Botón de menú móvil presente", 'for="__drawer"' in index_html)
    check("Buscador con texto en español", "Búsqueda" in index_html)
    check("Atributo lang=es en el documento", '<html lang="es"' in index_html)


def test_layout_and_styles() -> None:
    print("\n[4] Layout, héroes y pie")
    css_text = read(DOCS / "assets" / "css" / "ludatam.css")
    for module in sorted((DOCS / "assets" / "css" / "ludatam").glob("*.css")):
        css_text += "\n" + read(module)

    check("Sidebar ocultado en escritorio", re.search(r"\.md-sidebar--primary[^{]*\{[^}]*display:\s*none", css_text) is not None)
    check("Sidebar secundario oculto en escritorio", re.search(r"\.md-sidebar--secondary[^{]*\{[^}]*display:\s*none", css_text) is not None)
    check("Diseño responsive por grilla", "grid-template-columns" in css_text)
    check("Media print definida", "@media print" in css_text)
    check("Preferencia de movimiento reducido", "prefers-reduced-motion" in css_text)

    home_html = read(SITE / "index.html")
    check("Portada con héroe institucional", 'class="ludatam-hero"' in home_html)
    check("Portada referencia la ilustración local", "hero-ludatam.svg" in home_html)
    check("Portada con tarjetas de sección", 'class="ludatam-tile"' in home_html)
    check("Portada con línea de tiempo", 'class="ludatam-timeline"' in home_html)
    check("Portada con llamada a la acción", 'class="ludatam-cta"' in home_html)
    check("Imagen del héroe publicada", (SITE / "assets" / "images" / "hero-ludatam.svg").is_file())

    section_expectations = {
        "presentacion/index.html": "ludatam-page-hero",
        "proxima-edicion/index.html": "ludatam-page-hero--next",
        "catalogo-juegos/index.html": "ludatam-page-hero--games",
        "contacto/index.html": "ludatam-page-hero--contact",
    }
    for rel, marker in section_expectations.items():
        html = read(SITE / rel)
        check(f"Héroe de sección en {rel}", marker in html)

    index_footer = read(SITE / "index.html")
    check("Pie institucional publicado", 'class="md-footer ludatam-footer"' in index_footer)
    check("Pie con acceso a Administración", "Administración" in index_footer)
    check("Pie con navegación de secciones", "Secciones" in index_footer)


def test_record_pages() -> None:
    print("\n[5] Fichas individuales con héroe")
    # game-004 es el registro público de demostración (estado no_verificado con
    # demo: true). game-001 está oculto por política editorial y solo muestra el
    # aviso de no publicación, por eso no se usa como modelo de ficha completa.
    game_html = read(SITE / "juegos" / "game-004" / "index.html")
    check("Ficha con héroe de registro", 'class="ludatam-page-hero ludatam-page-hero--games"' in game_html)
    check("Ficha con marca de provisionalidad", "ludatam-hero__flag" in game_html)
    check("Ficha conserva aviso provisional", "ludatam-notice" in game_html)
    check("Ficha conserva bloque de datos", "ludatam-facts" in game_html)
    check("Ficha conserva relaciones", "ludatam-relations" in game_html)


    catalog_html = read(SITE / "catalogo-juegos" / "index.html")
    check("Tarjetas con rótulo de categoría", 'class="ludatam-card__eyebrow"' in catalog_html)
    check("Tarjetas con distintivo provisional", 'class="ludatam-card__flag"' in catalog_html)
    check("Tarjetas marcadas como provisionales", 'data-provisional="true"' in catalog_html)


def test_localization_and_admin() -> None:
    print("\n[6] Español general y Decap")
    html_files = list(SITE.rglob("*.html"))
    check("Documentos HTML encontrados", len(html_files) >= 16, f"{len(html_files)} archivos")
    check("Todos los HTML declaran lang=es",
          all('<html lang="es"' in read(p) for p in html_files))

    config = read(BASE / "admin" / "config.yml")
    check("Decap con locale en español", re.search(r"^locale:\s*es\b", config, re.M) is not None)
    site_config = read(SITE / "admin" / "config.yml")
    check("Config Decap publicada con locale es", "locale: es" in site_config)

    not_found = read(SITE / "404.html")
    check("404 en español", "Página no encontrada" in not_found)
    check("404 con enlace de regreso al inicio", "Volver al inicio" in not_found)

    forbidden = ("Getting started", "Search the docs", "Table of contents", "Edit this page")
    offenders = []
    for html_file in html_files:
        text = read(html_file)
        for needle in forbidden:
            if needle in text:
                offenders.append(f"{html_file.relative_to(SITE)}: {needle}")
    check("Sin textos de interfaz en inglés", not offenders, "; ".join(offenders[:3]))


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
    test_configuration()
    test_top_navigation()
    test_layout_and_styles()
    test_record_pages()
    test_localization_and_admin()
    return summarize()


if __name__ == "__main__":
    sys.exit(main())
