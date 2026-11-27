# -*- coding: utf-8 -*-
"""Hook de MkDocs para LUDATAM.

Ruta: mkdocs.yml -> hooks/ludatam.py
Hook ejecutado durante la generación del sitio (mkdocs build).

Genera, sin dependencias externas:
  * catálogos con filtros combinables a partir de los archivos de content/;
  * bloques de datos y relaciones en cada ficha;
  * un aviso visible para los contenidos marcados como provisionales.

Relaciones:
  * Lee: content/ (ediciones, juegos, participantes, actividades, conferencias, novedades)
  * Produce: HTML enriquecido inyectado en las páginas de docs/
  * Consume: admin/config.yml (esquema del CMS, solo lectura)
"""

from __future__ import annotations

import html
import logging
import re
from pathlib import Path

import yaml
from mkdocs.utils import get_relative_url

log = logging.getLogger("mkdocs.hooks.ludatam")

BASE_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = BASE_DIR / "content"

COLLECTIONS = {
    "ediciones": {"kind": "edition", "id_field": "edition_id"},
    "juegos": {"kind": "game", "id_field": "game_id"},
    "participantes": {"kind": "participant", "id_field": "participant_id"},
    "actividades": {"kind": "activity", "id_field": "activity_id"},
    "conferencias": {"kind": "conference", "id_field": "conference_id"},
    "novedades": {"kind": "news", "id_field": "news_id"},
}

CATALOGS = {
    "catalogo-juegos.md": {
        "kind": "game",
        "heading": "Juegos registrados",
        "filters": [("edition", "Edición"), ("category", "Categoría")],
        "sort": "title",
        "sort_reverse": False,
    },
    "actividades.md": {
        "kind": "activity",
        "heading": "Actividades registradas",
        "filters": [("edition", "Edición"), ("type", "Tipo")],
        "sort": "title",
        "sort_reverse": False,
    },
    "ediciones.md": {
        "kind": "edition",
        "heading": "Archivo de ediciones",
        "filters": [("year", "Año"), ("status", "Estado")],
        "sort": "year",
        "sort_reverse": True,
    },
    "participantes.md": {
        "kind": "participant",
        "heading": "Participantes registrados",
        "filters": [("country", "País")],
        "sort": "title",
        "sort_reverse": False,
    },
    "conferencias.md": {
        "kind": "conference",
        "heading": "Conferencias registradas",
        "filters": [("edition", "Edición")],
        "sort": "title",
        "sort_reverse": False,
    },
    "novedades.md": {
        "kind": "news",
        "heading": "Novedades registradas",
        "filters": [("category", "Categoría"), ("edition", "Edición")],
        "sort": "date",
        "sort_reverse": True,
    },
    "proxima-edicion.md": {
        "kind": "edition",
        "heading": "Ediciones registradas",
        "filters": [("year", "Año"), ("status", "Estado")],
        "sort": "year",
        "sort_reverse": True,
    },
}

# ---------------------------------------------------------------------------
# Sistema editorial de veracidad (auditoría integral de contenidos)
# ---------------------------------------------------------------------------
# Estados editoriales conceptuales:
#   confirmado    -> respaldado por fuentes verificables; se publica.
#   historico     -> información de ediciones pasadas verificada; se publica.
#   pendiente     -> aún no anunciado oficialmente; se publica solo con
#                    mensajes honestos de estado (sin datos inventados).
#   no_verificado -> demostración o dato sin comprobar; NO se publica, salvo
#                    la excepción académica de `demo: true` (ejemplos de
#                    funcionamiento, siempre identificados como demostración).
EDITORIAL_STATES = ("confirmado", "historico", "pendiente", "no_verificado")

EDITORIAL_LABELS = {
    "confirmado": "Confirmado por fuente verificable",
    "historico": "Histórico verificado",
    "pendiente": "Pendiente de confirmación",
    "no_verificado": "No verificado",
}


def editorial_state(meta: dict) -> str:
    """Estado editorial de un registro.

    1. Usa `estado_editorial` si está declarado explícitamente.
    2. Si no, deriva: `demo` o `provisional` -> no_verificado.
    3. En ausencia de marcas -> confirmado (compatibilidad con los
       registros existentes que ya pasaban la validación del proyecto).
    """
    raw = str(meta.get("estado_editorial") or "").strip().lower()
    if raw in EDITORIAL_STATES:
        return raw
    if meta.get("demo") or meta.get("provisional"):
        return "no_verificado"
    return "confirmado"


def is_public_record(meta: dict) -> bool:
    """Política de publicación de registros.

    * confirmado / historico / pendiente -> visibles en el sitio público.
    * no_verificado -> oculto, EXCEPTO cuando el registro es una
      demostración académica explícita (`demo: true`): esos ejemplos se
      conservan visibles porque la documentación académica del proyecto y
      sus suites exigen mostrarlos, siempre que estén identificados
      inequívocamente como demostraciones (distintivos, avisos y esta
      política). Cualquier otro registro no verificado queda oculto: su
      ficha responde con un aviso de no publicación y no aparece en
      catálogos, programación, relaciones ni búsqueda de contenido.
    """
    state = editorial_state(meta)
    if state in ("confirmado", "historico", "pendiente"):
        return True
    return bool(meta.get("demo"))


# kind -> lista de registros; kind -> {id: registro}
RECORDS: dict[str, list[dict]] = {}
BY_ID: dict[str, dict[str, dict]] = {}

MONTHS = {
    "01": "enero", "02": "febrero", "03": "marzo", "04": "abril",
    "05": "mayo", "06": "junio", "07": "julio", "08": "agosto",
    "09": "septiembre", "10": "octubre", "11": "noviembre", "12": "diciembre",
}

# Estilo visual del héroe de cada página de sección.
SECTION_HERO_STYLES = {
    "presentacion.md": "",
    "programacion.md": "ludatam-page-hero--activities",
    "ediciones.md": "ludatam-page-hero--editions",
    "ediciones-anteriores.md": "ludatam-page-hero--editions",
    "proxima-edicion.md": "ludatam-page-hero--next",
    "catalogo-juegos.md": "ludatam-page-hero--games",
    "actividades.md": "ludatam-page-hero--activities",
    "participantes.md": "ludatam-page-hero--participants",
    "conferencias.md": "ludatam-page-hero--conferences",
    "novedades.md": "ludatam-page-hero--news",
    "contacto.md": "ludatam-page-hero--contact",
}

RECORD_EYEBROWS = {
    "edition": "Edición LUDATAM",
    "game": "Juego del catálogo",
    "participant": "Participante",
    "activity": "Actividad",
    "conference": "Conferencia",
    "news": "Novedad",
}

RECORD_HERO_STYLES = {
    "edition": "ludatam-page-hero--editions",
    "game": "ludatam-page-hero--games",
    "participant": "ludatam-page-hero--participants",
    "activity": "ludatam-page-hero--activities",
    "conference": "ludatam-page-hero--conferences",
    "news": "ludatam-page-hero--news",
}

DAY_NAMES = {
    0: "lunes", 1: "martes", 2: "miércoles", 3: "jueves",
    4: "viernes", 5: "sábado", 6: "domingo",
}

MONTH_NAMES = {
    1: "enero", 2: "febrero", 3: "marzo", 4: "abril",
    5: "mayo", 6: "junio", 7: "julio", 8: "agosto",
    9: "septiembre", 10: "octubre", 11: "noviembre", 12: "diciembre",
}


def _load_records() -> None:
    RECORDS.clear()
    BY_ID.clear()

    for folder, spec in COLLECTIONS.items():
        folder_path = CONTENT_DIR / folder
        kind = spec["kind"]
        RECORDS[kind] = []
        BY_ID[kind] = {}
        if not folder_path.is_dir():
            log.warning("LUDATAM: no existe la carpeta %s", folder_path)
            continue

        for path in sorted(folder_path.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
            if not match:
                log.warning("LUDATAM: %s no tiene front matter válido", path.name)
                continue
            try:
                meta = yaml.safe_load(match.group(1)) or {}
            except yaml.YAMLError as exc:
                log.warning("LUDATAM: YAML inválido en %s: %s", path.name, exc)
                continue

            record_id = meta.get(spec["id_field"])
            if not record_id:
                log.warning("LUDATAM: %s no define %s", path.name, spec["id_field"])
                continue

            record = {
                "id": str(record_id),
                "kind": kind,
                "meta": meta,
                "stem": path.stem,
                "url": f"{folder}/{path.stem}/",
                "body": match.group(2),
            }
            if str(record_id) in BY_ID[kind]:
                previous = BY_ID[kind][str(record_id)]
                log.error(
                    "LUDATAM: identificador duplicado '%s' en %s y %s.md; "
                    "se cancela la generación para evitar fichas ambiguas",
                    record_id,
                    path.name,
                    previous["stem"],
                )
                raise ValueError(
                    f"Identificador duplicado '{record_id}' en {path.name} y "
                    f"{previous['stem']}.md. Corregí los identificadores antes de construir."
                )
            RECORDS[kind].append(record)
            BY_ID[kind][str(record_id)] = record


def on_config(config):
    _load_records()
    log.info(
        "LUDATAM: registros cargados -> %s",
        ", ".join(f"{kind}: {len(items)}" for kind, items in RECORDS.items()),
    )
    return config


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _text(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _title(record: dict) -> str:
    meta = record["meta"]
    return _text(meta.get("title") or meta.get("name") or record["id"])


def _edition_label(edition_id: str) -> str:
    record = BY_ID.get("edition", {}).get(str(edition_id))
    if not record:
        return _text(edition_id)
    meta = record["meta"]
    title = _text(meta.get("title") or edition_id)
    year = meta.get("year")
    if year and str(year) not in title:
        return f"{title} ({year})"
    return title


def _edition_fact(edition_id: str, page) -> str:
    """Enlace a la edición solo si es publicable; si no, texto sin enlace."""
    edition = BY_ID.get("edition", {}).get(str(edition_id))
    label = _edition_label(edition_id)
    if edition and is_public_record(edition["meta"]):
        return _link(edition["url"], page, label)
    return _esc(label)


def _participant_label(participant_id: str) -> str:
    record = BY_ID.get("participant", {}).get(str(participant_id))
    if not record:
        return _text(participant_id)
    return _text(record["meta"].get("name") or participant_id)


def _link(target_url: str, page, label: str) -> str:
    href = get_relative_url(target_url, page.url)
    return f'<a href="{_esc(href)}">{_esc(label)}</a>'


def _date_label(meta: dict) -> str:
    value = meta.get("date")
    return _text(value)


def _edition_date_label(meta: dict) -> str:
    year = meta.get("year") or ""
    raw = _text(meta.get("date"))
    month = raw[5:7] if len(raw) >= 7 else ""
    if not raw:
        return "Por confirmar"
    label = f"{MONTHS.get(month, '')} de {year}".strip()
    if not label:
        label = raw or "Por confirmar"
    if meta.get("provisional"):
        label += " (fecha exacta por confirmar)"
    return label


def _image_src(meta: dict, page) -> str:
    """Normaliza la ruta de imagen declarada en front matter a una ruta relativa."""
    value = str(meta.get("image") or meta.get("photo") or "").strip()
    if not value:
        return ""
    if value.startswith(("http://", "https://")):
        return value
    # Admitir rutas "assets/images/x", "/assets/images/x" o solo "x.png".
    value = value.lstrip("/")
    if not value.startswith("assets/"):
        value = f"assets/images/{value}"
    return get_relative_url(value, page.url)


def _video_embed(url: str) -> str:
    """Convierte una URL de video en iframe embebido si el proveedor es conocido."""
    url = str(url or "").strip()
    if not url:
        return ""
    match = re.match(r"^https?://(?:www\.)?youtube\.com/watch\?[^#]*v=([A-Za-z0-9_-]{6,})", url)
    if not match:
        match = re.match(r"^https?://(?:www\.)?youtu\.be/([A-Za-z0-9_-]{6,})", url)
    if match:
        embed = f"https://www.youtube.com/embed/{match.group(1)}"
        return (
            '<div class="ludatam-video">'
            f'<iframe src="{_esc(embed)}" title="Video de la conferencia" '
            'loading="lazy" allow="accelerometer; autoplay; clipboard-write; '
            'encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>'
            f'<p class="ludatam-video__note">¿El video no se carga? '
            f'<a href="{_esc(url)}" target="_blank" rel="noopener noreferrer">Abrirlo en YouTube</a></p>'
            "</div>"
        )
    match = re.match(r"^https?://(?:www\.)?vimeo\.com/([0-9]+)", url)
    if match:
        embed = f"https://player.vimeo.com/video/{match.group(1)}"
        return (
            '<div class="ludatam-video">'
            f'<iframe src="{_esc(embed)}" title="Video de la conferencia" '
            'loading="lazy" allow="autoplay; fullscreen; picture-in-picture" '
            'allowfullscreen></iframe>'
            f'<p class="ludatam-video__note">¿El video no se carga? '
            f'<a href="{_esc(url)}" target="_blank" rel="noopener noreferrer">Abrirlo en Vimeo</a></p>'
            "</div>"
        )
    return (
        '<p class="ludatam-video ludatam-video--link">'
        f'<a href="{_esc(url)}" target="_blank" rel="noopener noreferrer">'
        "Ver video en un sitio externo</a></p>"
    )


def _summary(meta: dict, limit: int = 220) -> str:
    text = ""
    for key in ("description", "bio", "content"):
        value = meta.get(key)
        if value:
            text = _text(value)
            break
    if not text:
        return ""
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def _facts(kind: str, record: dict, page) -> list[tuple[str, str]]:
    meta = record["meta"]
    rows: list[tuple[str, str]] = []

    if kind == "edition":
        rows.append(("Año", _esc(meta.get("year", "Por confirmar"))))
        rows.append(("Fecha", _esc(_edition_date_label(meta))))
        rows.append(("Estado", _esc(meta.get("status", "Por confirmar"))))
    elif kind == "game":
        rows.append(("Tipo/Categoría", _esc(meta.get("category", "Por confirmar"))))
        rows.append(("Equipo creador", _esc(meta.get("creator") or "Por confirmar")))
        rows.append(("Institución/Colectivo", _esc(meta.get("institution") or "Por confirmar")))
        links = meta.get("links") or []
        if links:
            items = "".join(
                f'<li><a href="{_esc(link)}" target="_blank" rel="noopener noreferrer">{_esc(link)}</a></li>'
                for link in links
            )
            rows.append(("Enlaces", f"<ul>{items}</ul>"))
        else:
            rows.append(("Enlaces", "Por confirmar"))
        if meta.get("edition"):
            rows.append(("Edición", _edition_fact(str(meta["edition"]), page)))
    elif kind == "activity":
        rows.append(("Tipo", _esc(meta.get("type", "Por confirmar"))))
        rows.append(("Duración", _esc(meta.get("duration", "Por confirmar"))))
        if meta.get("edition"):
            rows.append(("Edición", _edition_fact(str(meta["edition"]), page)))
        participants = meta.get("participants") or []
        rows.append(("Participantes", _esc(len(participants))))
    elif kind == "participant":
        rows.append(("País", _esc(meta.get("country", "Por confirmar"))))
        rows.append(("Afiliación", _esc(meta.get("affiliation", "Por confirmar"))))
    elif kind == "conference":
        rows.append(("Ponente", _esc(meta.get("speaker", "Por confirmar"))))
        rows.append(("Duración", _esc(meta.get("duration", "Por confirmar"))))
        if meta.get("edition"):
            rows.append(("Edición", _edition_fact(str(meta["edition"]), page)))
    elif kind == "news":
        rows.append(("Fecha", _esc(_date_label(meta) or "Por confirmar")))
        rows.append(("Categoría", _esc(meta.get("category", "Por confirmar"))))
        if meta.get("edition"):
            rows.append(("Edición", _edition_fact(str(meta["edition"]), page)))

    return rows


def _relations(kind: str, record: dict, page) -> list[tuple[str, list[str]]]:
    meta = record["meta"]
    groups: list[tuple[str, list[str]]] = []
    edition_id = str(meta.get("edition") or "")

    def related(kind_name: str, field: str, value: str) -> list[str]:
        links = []
        for item in RECORDS.get(kind_name, []):
            if not is_public_record(item["meta"]):
                continue
            item_value = item["meta"].get(field)
            if isinstance(item_value, list):
                if value in [str(v) for v in item_value]:
                    links.append(_link(item["url"], page, _title(item)))
            elif str(item_value or "") == value:
                links.append(_link(item["url"], page, _title(item)))
        return links

    if kind == "edition":
        for kind_name, label in (
            ("game", "Juegos"),
            ("activity", "Actividades"),
            ("conference", "Conferencias"),
            ("news", "Novedades"),
        ):
            links = related(kind_name, "edition", record["id"])
            if links:
                groups.append((label, links))
    else:
        if edition_id:
            edition = BY_ID.get("edition", {}).get(edition_id)
            if edition and is_public_record(edition["meta"]):
                groups.append(("Edición", [_link(edition["url"], page, _edition_label(edition_id))]))

    if kind in ("activity", "conference"):
        participant_ids = [str(value) for value in (meta.get("participants") or [])]
        links = []
        for participant_id in participant_ids:
            participant = BY_ID.get("participant", {}).get(participant_id)
            if participant:
                if is_public_record(participant["meta"]):
                    links.append(_link(participant["url"], page, _title(participant)))
            else:
                links.append(_esc(participant_id))
        if links:
            groups.append(("Participantes", links))

    if kind == "participant":
        for kind_name, label in (("activity", "Actividades"), ("conference", "Conferencias")):
            links = related(kind_name, "participants", record["id"])
            if links:
                groups.append((label, links))

    return groups


def _render_facts(rows: list[tuple[str, str]]) -> str:
    if not rows:
        return ""
    parts = ['<div class="ludatam-facts">', "<h2>Datos de la ficha</h2>", "<dl>"]
    for label, value in rows:
        parts.append(f"<dt>{_esc(label)}</dt><dd>{value}</dd>")
    parts.append("</dl></div>")
    return "".join(parts)


def _render_relations(groups: list[tuple[str, list[str]]]) -> str:
    if not groups:
        return ""
    parts = ['<div class="ludatam-relations">', "<h2>Relaciones</h2>", "<dl>"]
    for label, links in groups:
        items = "".join(f"<li>{link}</li>" for link in links)
        parts.append(f"<dt>{_esc(label)}</dt><dd><ul>{items}</ul></dd>")
    parts.append("</dl></div>")
    return "".join(parts)


def _catalog_value(record: dict, key: str) -> str:
    meta = record["meta"]
    if key == "edition":
        return str(meta.get("edition") or "")
    if key == "year":
        return str(meta.get("year") or "")
    if key == "date":
        return _text(meta.get("date"))
    return str(meta.get(key) or "")


def _filter_label(key: str, value: str) -> str:
    if key == "edition":
        return _edition_label(value)
    return value or "Sin especificar"


def _card_meta(kind: str, record: dict) -> str:
    meta = record["meta"]
    bits: list[str] = []

    if kind == "edition":
        bits.append(f"Año {meta.get('year', 'por confirmar')}")
        bits.append(f"Estado: {meta.get('status', 'por confirmar')}")
    elif kind == "game":
        bits.append(f"Categoría: {meta.get('category', 'por confirmar')}")
        if meta.get("edition"):
            bits.append(f"Edición: {_edition_label(str(meta['edition']))}")
        if meta.get("creator"):
            bits.append(f"Equipo: {meta['creator']}")
        if meta.get("institution"):
            bits.append(f"Institución: {meta['institution']}")
    elif kind == "activity":
        bits.append(f"Tipo: {meta.get('type', 'por confirmar')}")
        bits.append(f"Duración: {meta.get('duration', 'por confirmar')}")
        if meta.get("edition"):
            bits.append(f"Edición: {_edition_label(str(meta['edition']))}")
        participants = meta.get("participants") or []
        bits.append(f"{len(participants)} participante(s)")
    elif kind == "participant":
        bits.append(str(meta.get("country", "País por confirmar")))
        if meta.get("affiliation"):
            bits.append(str(meta["affiliation"]))
    elif kind == "conference":
        bits.append(f"Ponente: {meta.get('speaker', 'por confirmar')}")
        bits.append(f"Duración: {meta.get('duration', 'por confirmar')}")
        if meta.get("edition"):
            bits.append(f"Edición: {_edition_label(str(meta['edition']))}")
    elif kind == "news":
        bits.append(str(meta.get("date") or "Fecha por confirmar"))
        bits.append(f"Categoría: {meta.get('category', 'por confirmar')}")

    # Estado editorial visible en tarjetas (solo estados que exigen
    # transparencia: histórico y pendiente; el resto ya tiene distintivo).
    state = editorial_state(meta)
    if state in ("historico", "pendiente"):
        bits.append(EDITORIAL_LABELS[state])

    if meta.get("provisional"):
        bits.append("Contenido provisional")

    return " · ".join(_text(bit) for bit in bits if _text(bit))


def _card_eyebrow(kind: str, record: dict) -> str:
    meta = record["meta"]
    if kind == "game":
        return _text(meta.get("category") or "Juego")
    if kind == "edition":
        year = meta.get("year")
        return f"Edición {year}" if year else "Edición"
    if kind == "participant":
        return _text(meta.get("country") or "Participante")
    if kind == "activity":
        return _text(meta.get("type") or "Actividad")
    if kind == "conference":
        return _text(meta.get("speaker") or "Conferencia")
    if kind == "news":
        return _text(meta.get("category") or "Novedad")
    return RECORD_EYEBROWS.get(kind, "Registro")


def _render_card(kind: str, record: dict, page) -> str:
    meta = record["meta"]
    title = _title(record)
    summary = _summary(meta)
    meta_line = _card_meta(kind, record)
    eyebrow = _card_eyebrow(kind, record)
    href = get_relative_url(record["url"], page.url)
    search = " ".join(
        filter(
            None,
            [
                title,
                summary,
                meta_line,
                *[str(value) for value in meta.values() if isinstance(value, (str, int, float))],
            ],
        )
    )

    attributes = [
        'class="ludatam-card"',
        f'data-search="{_esc(search)}"',
    ]
    if meta.get("provisional"):
        attributes.append('data-provisional="true"')
    for key in ("edition", "category", "type", "country", "year", "status"):
        value = _catalog_value(record, key)
        if value:
            attributes.append(f'data-{key}="{_esc(value)}"')

    body = [
        f'<article {" ".join(attributes)}>',
    ]
    image = _image_src(meta, page)
    if image:
        alt = _text(meta.get("title") or meta.get("name") or "Imagen del registro")
        body.append(f'<img class="ludatam-card__media" src="{_esc(image)}" alt="{_esc(alt)}" loading="lazy">')
    if eyebrow:
        body.append(f'<p class="ludatam-card__eyebrow">{_esc(eyebrow)}</p>')
    if meta.get("demo"):
        body.append('<span class="ludatam-card__flag ludatam-card__flag--demo">Demostración</span>')
    if meta.get("provisional"):
        body.append('<span class="ludatam-card__flag">Provisional</span>')
    body.append(f'<h3><a href="{_esc(href)}">{_esc(title)}</a></h3>')
    if meta_line:
        body.append(f'<p class="ludatam-meta">{_esc(meta_line)}</p>')
    if summary:
        body.append(f'<p class="ludatam-summary">{_esc(summary)}</p>')
    body.append(f'<a class="ludatam-link" href="{_esc(href)}">Ver ficha →</a>')
    body.append("</article>")
    return "".join(body)


def _render_catalog(page, config: dict) -> str:
    kind = config["kind"]
    records = [
        record for record in RECORDS.get(kind, [])
        if is_public_record(record["meta"])
    ]

    sort_key = config.get("sort", "title")
    if sort_key == "title":
        records.sort(key=lambda item: _title(item).lower(), reverse=config.get("sort_reverse", False))
    else:
        records.sort(
            key=lambda item: _catalog_value(item, sort_key).lower(),
            reverse=config.get("sort_reverse", False),
        )

    filters = config.get("filters", [])
    controls = []
    for key, label in filters:
        values = sorted(
            {_catalog_value(record, key) for record in records if _catalog_value(record, key)},
            key=lambda value: _filter_label(key, value).lower(),
        )
        options = ['<option value="">Todos</option>']
        for value in values:
            options.append(
                f'<option value="{_esc(value)}">{_esc(_filter_label(key, value))}</option>'
            )
        controls.append(
            f'<label>{_esc(label)}'
            f'<select class="ludatam-filter" data-filter="{_esc(key)}">{"".join(options)}</select>'
            "</label>"
        )

    controls.append(
        '<label>Buscar<input type="search" class="ludatam-search" '
        'placeholder="Título, descripción o etiqueta" '
        'aria-label="Buscar en el catálogo"></label>'
    )
    controls.append('<button type="button" class="ludatam-reset">Limpiar filtros</button>')
    controls.append('<span class="ludatam-count" aria-live="polite"></span>')

    if records:
        cards = "".join(_render_card(kind, record, page) for record in records)
        empty_hidden = " hidden"
        empty_message = "No hay resultados con los filtros seleccionados."
    else:
        cards = ""
        empty_hidden = ""
        empty_message = (
            "Todavía no hay registros publicados en esta sección. "
            "Los contenidos aparecen aquí cuando su estado editorial permite publicarlos."
        )

    return (
        f'<div class="ludatam-catalog" data-catalog="{_esc(kind)}">'
        f'<h2>{_esc(config["heading"])}</h2>'
        f'<div class="ludatam-filters" role="group" '
        f'aria-label="Filtros de {_esc(config["heading"])}">{"".join(controls)}</div>'
        f'<div class="ludatam-grid">{cards}</div>'
        f'<p class="ludatam-empty"{empty_hidden}>{_esc(empty_message)}</p>'
        "</div>"
    )


def _provisional_notice() -> str:
    return (
        '<div class="ludatam-notice" role="note">'
        "<strong>Contenido provisional.</strong> Esta ficha se conserva como ejemplo "
        "de estructura: sus datos <em>no están verificados</em>, no constituyen "
        "información oficial y deben completarse con información institucional "
        "confirmada antes de su publicación definitiva."
        "</div>"
    )


def _demo_notice() -> str:
    return (
        '<div class="ludatam-notice ludatam-notice--demo" role="note">'
        "<strong>Contenido de demostración.</strong> Este registro forma parte "
        "de la muestra usada para evidenciar el funcionamiento del sitio y "
        "<em>no corresponde a información real</em> del encuentro. Debe "
        "reemplazarse por datos verificados antes de cualquier publicación."
        "</div>"
    )


def _source_note(meta: dict) -> str:
    """Nota de fuente verificable de un registro.

    Usa la clase propia `ludatam-source` (nunca `ludatam-notice`) para no
    confundirse con los avisos de contenido provisional o demostración.
    """
    name = _text(meta.get("fuente_nombre"))
    url = _text(meta.get("fuente_url"))
    checked = _text(meta.get("fecha_verificacion"))
    if not name and not url:
        return ""
    if url:
        label = name or url
        source = f'<a href="{_esc(url)}" rel="noopener noreferrer">{_esc(label)}</a>'
    else:
        source = _esc(name)
    parts = [f"Fuente: {source}"]
    if checked:
        parts.append(f"verificado el {_esc(checked)}")
    return f'<p class="ludatam-source">{" · ".join(parts)}</p>'


def _hidden_notice() -> str:
    """Aviso de ficha no publicada (sin verificación documental suficiente)."""
    return (
        '<div class="ludatam-notice ludatam-notice--hidden" role="note">'
        "<strong>Contenido no publicado.</strong> Este registro no cuenta con "
        "verificación documental suficiente y queda excluido del sitio público: "
        "no aparece en catálogos, programación, relaciones ni búsquedas. Se "
        "conserva en el repositorio para su revisión editorial."
        "</div>"
    )


def _render_record_media(record: dict, page) -> str:
    meta = record.get("meta", {}) if record else {}
    image = _image_src(meta, page)
    if not image:
        return ""
    alt = _text(meta.get("title") or meta.get("name") or "Imagen del registro")
    return (
        f'\n<figure class="ludatam-record-media">'
        f'<img src="{_esc(image)}" alt="{_esc(alt)}">'
        f"</figure>\n"
    )


def _split_leading_h1(markdown: str) -> tuple[str, str]:
    """Separa el primer H1 del resto del Markdown, si existe."""
    match = re.match(r"^\s*#\s+(.+?)\s*(?:\n+|$)", markdown)
    if not match:
        return "", markdown
    return match.group(1).strip(), markdown[match.end():]


def _render_page_hero(
    title: str,
    lead: str = "",
    eyebrow: str = "",
    style: str = "",
    provisional: bool = False,
    demo: bool = False,
    editorial: str = "",
) -> str:
    classes = "ludatam-page-hero"
    if style:
        classes += f" {style}"
    parts = [f'<div class="{classes}">']
    if eyebrow:
        parts.append(f'<p class="ludatam-eyebrow">{_esc(eyebrow)}</p>')
    parts.append(f"<h1>{_esc(title)}</h1>")
    if lead:
        parts.append(f'<p class="ludatam-lead">{_esc(lead)}</p>')
    if editorial == "historico":
        parts.append(
            '<p class="ludatam-hero__flag ludatam-hero__flag--hist">'
            "Histórico verificado · información de una edición ya realizada, "
            "contrastada con fuentes institucionales"
            "</p>"
        )
    elif editorial == "pendiente":
        parts.append(
            '<p class="ludatam-hero__flag ludatam-hero__flag--pend">'
            "Pendiente de confirmación · fecha, sede y programa oficiales "
            "aún no publicados"
            "</p>"
        )
    if provisional:
        parts.append('<p class="ludatam-hero__flag">Contenido provisional · pendiente de validación institucional</p>')
    if demo:
        parts.append('<p class="ludatam-hero__flag ludatam-hero__flag--demo">Contenido de demostración · muestra para ilustrar el funcionamiento del sitio</p>')
    parts.append("</div>")
    return "".join(parts)


def _record_lead(meta: dict) -> str:
    text = _summary(meta, 320)
    return text


def _format_time(value) -> str:
    raw = _text(value)
    if raw.lower() in ("none", "null", "~"):
        return ""
    return raw


def _schedule_day_block(date_value) -> str:
    """Bloque visual de día/mes a partir de una fecha ISO (YYYY-MM-DD)."""
    raw = _text(date_value)
    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", raw)
    if not match:
        return f'<div class="ludatam-day"><span class="ludatam-day__weekday">Fecha por confirmar</span></div>'
    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
    try:
        import datetime as _dt

        d = _dt.date(year, month, day)
        weekday = DAY_NAMES[d.weekday()]
    except ValueError:
        weekday = ""
    return (
        '<div class="ludatam-day" aria-hidden="true">'
        f'<span class="ludatam-day__weekday">{weekday}</span>'
        f'<span class="ludatam-day__num">{_esc(day)}</span>'
        f'<span class="ludatam-day__month">{MONTH_NAMES.get(month, "")} {year}</span>'
        "</div>"
    )


def _render_schedule(page) -> str:
    """Cronograma generado desde las actividades con fecha de programación."""
    records = [
        record for record in RECORDS.get("activity", [])
        if record["meta"].get("schedule_date")
        and is_public_record(record["meta"])
        and not record["meta"].get("demo")
    ]
    if not records:
        # Sin actividades publicadas con día y hora no hay cronograma que mostrar.
        # Se explica en lugar de dejar el bloque vacío.
        return (
            '<div class="ludatam-catalog ludatam-schedule" data-catalog="schedule">'
            "<h2>Programación registrada</h2>"
            '<p class="ludatam-empty">Todavía no hay actividades publicadas con día y hora '
            "asignados. El cronograma se completa automáticamente cuando una actividad "
            "publicada incluye fecha de programación.</p>"
            "</div>"
        )

    def sort_key(item):
        return _text(item["meta"].get("schedule_date")), _text(item["meta"].get("start_time"))

    records.sort(key=sort_key)

    controls, options = [], ['<option value="">Todas</option>']
    editions = sorted(
        {str(record["meta"].get("edition")) for record in records if record["meta"].get("edition")},
        key=lambda value: _edition_label(value).lower(),
    )
    for value in editions:
        options.append(f'<option value="{_esc(value)}">{_esc(_edition_label(value))}</option>')
    controls.append(
        f'<label>Edición<select class="ludatam-filter" data-filter="edition">{"".join(options)}</select></label>'
    )
    types = sorted(
        {str(record["meta"].get("type") or "") for record in records if record["meta"].get("type")},
        key=str.lower,
    )
    type_options = ['<option value="">Todos</option>']
    for value in types:
        type_options.append(f'<option value="{_esc(value)}">{_esc(value)}</option>')
    controls.append(
        f'<label>Tipo<select class="ludatam-filter" data-filter="type">{"".join(type_options)}</select></label>'
    )
    controls.append(
        '<label>Buscar<input type="search" class="ludatam-search" '
        'placeholder="Actividad, participante o lugar" aria-label="Buscar en la programación"></label>'
    )
    controls.append('<button type="button" class="ludatam-reset">Limpiar filtros</button>')
    controls.append('<span class="ludatam-count" aria-live="polite"></span>')

    cards = []
    for record in records:
        meta = record["meta"]
        title = _title(record)
        href = get_relative_url(record["url"], page.url)
        participants = []
        for pid in meta.get("participants") or []:
            pid_str = str(pid)
            target = BY_ID.get("participant", {}).get(pid_str)
            if target and is_public_record(target["meta"]):
                participants.append(_link(target["url"], page, _title(target)))
            elif target:
                participants.append(_esc(_title(target)))
            else:
                participants.append(_esc(pid_str))
        search = " ".join(
            filter(None, [
                title,
                _text(meta.get("description")),
                _text(meta.get("venue")),
                _text(meta.get("type")),
                _edition_label(str(meta.get("edition", ""))),
                *[_participant_label(str(pid)) for pid in (meta.get("participants") or [])],
            ])
        )

        attributes = [
            'class="ludatam-card ludatam-session"',
            f'data-search="{_esc(search)}"',
            f'data-edition="{_esc(meta.get("edition", ""))}"',
            f'data-type="{_esc(meta.get("type", ""))}"',
        ]
        time_range = f"{_format_time(meta.get('start_time'))} – {_format_time(meta.get('end_time'))}".strip(" –")
        meta_line = " · ".join(
            part for part in (_text(meta.get("type")), _text(meta.get("venue")), _text(meta.get("duration"))) if part
        )

        body = [f'<article {" ".join(attributes)}>']
        body.append(_schedule_day_block(meta.get("schedule_date")))
        body.append('<div class="ludatam-session__body">')
        if time_range:
            body.append(f'<p class="ludatam-session__time">{_esc(time_range)} h</p>')
        if meta_line:
            body.append(f'<p class="ludatam-meta">{_esc(meta_line)}</p>')
        body.append(f'<h3><a href="{_esc(href)}">{_esc(title)}</a></h3>')
        if meta.get("description"):
            body.append(f'<p class="ludatam-summary">{_esc(_summary(meta, 240))}</p>')
        if participants:
            body.append(
                '<div class="ludatam-session__participants"><strong>Participantes:</strong> '
                + ", ".join(participants)
                + "</div>"
            )
        if meta.get("demo"):
            body.append('<p class="ludatam-card__flag ludatam-card__flag--demo">Demostración</p>')
        elif meta.get("provisional"):
            body.append('<p class="ludatam-card__flag">Provisional</p>')
        body.append("</div></article>")
        cards.append("".join(body))

    return (
        f'<div class="ludatam-catalog ludatam-schedule" data-catalog="schedule">'
        f'<h2>Programación registrada</h2>'
        f'<div class="ludatam-filters" role="group" aria-label="Filtros de la programación">{"".join(controls)}</div>'
        f'<div class="ludatam-grid ludatam-sessions">{"".join(cards)}</div>'
        f'<p class="ludatam-empty" hidden>No hay resultados con los filtros seleccionados.</p>'
        "</div>"
    )


def on_page_markdown(markdown, page, config, files):
    src_uri = page.file.src_uri
    meta = page.meta or {}

    # Fichas individuales provenientes de content/
    record_kind = None
    record = None
    for kind, spec in (
        ("edition", "edition_id"),
        ("game", "game_id"),
        ("participant", "participant_id"),
        ("activity", "activity_id"),
        ("conference", "conference_id"),
        ("news", "news_id"),
    ):
        if meta.get(spec):
            record_kind = kind
            record = BY_ID.get(kind, {}).get(str(meta[spec]))
            if record is None:
                record = {"id": str(meta[spec]), "kind": kind, "meta": meta}
            break

    additions: list[str] = []

    # Registro no publicable (sin verificación documental suficiente): la
    # ficha responde con un aviso honesto y no expone datos, medios ni
    # relaciones. El archivo fuente se conserva íntegro en el repositorio
    # para su revisión editorial.
    if record is not None and record_kind is not None and not is_public_record(record["meta"]):
        page.meta["title"] = "Contenido no publicado"
        page.meta["description"] = (
            "Registro sin verificación documental: no se publica en el sitio."
        )
        if hasattr(page, "_title"):
            page._title = "Contenido no publicado"
        return (
            _render_page_hero(
                "Contenido no publicado",
                lead="Este registro no tiene verificación documental suficiente "
                     "para publicarse en el sitio.",
                eyebrow="Registro no publicado",
                style=RECORD_HERO_STYLES.get(record_kind, ""),
                editorial=editorial_state(record["meta"]),
            )
            + "\n\n"
            + _hidden_notice()
            + "\n\n"
            + _source_note(record["meta"])
        )

    # Héroe de página: se construye a partir del H1 para conservar el contenido
    # editable y evitar títulos duplicados.
    title, rest = _split_leading_h1(markdown)
    if title:
        # El H1 pasa a formar parte del héroe; se conserva el título corto de
        # la pestaña y los metadatos desde el front matter.
        if record is not None and record_kind is not None:
            if not page.meta.get("description"):
                summary = _summary(record["meta"], 180)
                if summary:
                    page.meta["description"] = summary
            markdown = (
                _render_page_hero(
                    title,
                    lead=_record_lead(record["meta"]),
                    eyebrow=RECORD_EYEBROWS.get(record_kind, "Registro"),
                    style=RECORD_HERO_STYLES.get(record_kind, ""),
                    provisional=bool(meta.get("provisional")),
                    demo=bool(meta.get("demo")),
                    editorial=editorial_state(record["meta"]),
                )
                + _render_record_media(record, page)
                + "\n\n"
                + rest
            )
        elif meta.get("hero"):
            markdown = (
                _render_page_hero(
                    title,
                    lead=_text(meta.get("description")),
                    eyebrow=_text(meta.get("hero_eyebrow")),
                    style=SECTION_HERO_STYLES.get(src_uri, ""),
                )
                + "\n\n"
                + rest
            )

    if record is not None and record_kind is not None:
        if meta.get("demo"):
            additions.append(_demo_notice())
        if meta.get("provisional"):
            additions.append(_provisional_notice())
        additions.append(_source_note(record["meta"]))
        additions.append(_render_facts(_facts(record_kind, record, page)))
        if record_kind == "conference":
            video = _video_embed(meta.get("video_url"))
            if video:
                additions.append(video)
        additions.append(_render_relations(_relations(record_kind, record, page)))

    if src_uri == "programacion.md":
        additions.append(_render_schedule(page))

    catalog_config = CATALOGS.get(src_uri)
    if catalog_config is not None:
        additions.append(_render_catalog(page, catalog_config))

    additions = [item for item in additions if item]
    if not additions:
        return markdown
    return markdown.rstrip() + "\n\n" + "\n\n".join(additions) + "\n"
