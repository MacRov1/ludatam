#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LUDATAM - Validador integral de contenidos.

Comprueba las seis colecciones contra el esquema declarado en admin/config.yml
y contra las reglas que consume hooks/ludatam.py:

  * front matter YAML válido y estructura de mapa;
  * campos obligatorios y tipos de dato;
  * identificadores con patrón, únicos y coincidentes con el archivo;
  * fechas, horas, URLs y rutas de imágenes;
  * relaciones con ediciones y participantes existentes;
  * estados editoriales y opciones de los campos select;
  * enlaces internos del cuerpo Markdown;
  * campos desconocidos y cuerpos vacíos (advertencias).

Uso:
    python scripts/validate_contents.py

Salida:
    código 0 si no hay errores (las advertencias no bloquean);
    código 1 si hay errores.
"""

from __future__ import annotations

import datetime as dt
import posixpath
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import yaml

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content"
CONFIG_PATH = ROOT / "admin" / "config.yml"
DOCS_DIR = ROOT / "docs"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
FRONT_MATTER_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n?(.*)$", re.S)
MD_LINK_RE = re.compile(r"\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
HTML_LINK_RE = re.compile(r"""href\s*=\s*["']([^"']+)["']""", re.I)


class Validation:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.per_collection: dict[str, int] = {}
        self.provisional = 0

    def error(self, collection: str, path: Path, field: str, problem: str, solution: str) -> None:
        self.errors.append(
            f"[{collection}/{path.name}] campo '{field}': {problem}. Solución: {solution}"
        )

    def warning(self, collection: str, path: Path, field: str, problem: str, solution: str) -> None:
        self.warnings.append(
            f"[{collection}/{path.name}] campo '{field}': {problem}. Solución: {solution}"
        )


def load_schemas() -> dict[str, dict]:
    """Deriva las reglas de cada colección desde admin/config.yml."""
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    schemas: dict[str, dict] = {}
    for collection in config.get("collections", []):
        name = collection.get("name")
        folder = collection.get("folder")
        id_field = collection.get("identifier_field")
        if not name or not folder or not id_field:
            continue
        fields: dict[str, dict] = {}
        for field in collection.get("fields", []):
            field_name = field.get("name")
            if not field_name:
                continue
            pattern = field.get("pattern")
            pattern_regex = None
            pattern_message = ""
            if isinstance(pattern, list) and pattern:
                pattern_regex = pattern[0]
                if len(pattern) > 1:
                    pattern_message = str(pattern[1])
            elif isinstance(pattern, str):
                pattern_regex = pattern

            options = field.get("options") or []
            option_values = []
            for option in options:
                if isinstance(option, dict):
                    option_values.append(option.get("value"))
                else:
                    option_values.append(option)

            fields[field_name] = {
                "widget": field.get("widget", "string"),
                "required": bool(field.get("required")),
                "pattern": pattern_regex,
                "pattern_message": pattern_message,
                "options": option_values,
                "multiple": bool(field.get("multiple")),
                "relation_collection": field.get("collection"),
                "min": field.get("min"),
                "max": field.get("max"),
            }
        schemas[name] = {
            "folder": str(folder).strip("/\\"),
            "id_field": id_field,
            "fields": fields,
        }
    return schemas


def parse_front_matter(path: Path):
    text = path.read_text(encoding="utf-8")
    match = FRONT_MATTER_RE.match(text)
    if not match:
        return None, None, "No contiene front matter delimitado por ---"
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        return None, None, f"YAML inválido: {exc}"
    if not isinstance(meta, dict):
        return None, None, "El front matter no es un mapa YAML"
    return meta, match.group(2), None


def is_empty(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def parse_date(value):
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if DATE_RE.fullmatch(text):
            try:
                return dt.date.fromisoformat(text)
            except ValueError:
                return None
        candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
        try:
            return dt.datetime.fromisoformat(candidate).date()
        except ValueError:
            return None
    return None


def validate_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def media_path(value: str) -> Path | None:
    text = value.strip().replace("\\", "/")
    if text.startswith(("http://", "https://")):
        return None
    text = text.lstrip("/")
    if not text.startswith("assets/"):
        text = f"assets/images/{text}"
    return DOCS_DIR / text


def validate_body_links(
    validation: Validation,
    collection: str,
    path: Path,
    body: str,
) -> None:
    targets = [match.group(1) for match in MD_LINK_RE.finditer(body)]
    targets.extend(match.group(1) for match in HTML_LINK_RE.finditer(body))
    for target in targets:
        target = target.strip()
        if not target or target.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        if target.startswith(("http://", "https://")):
            if not validate_url(target):
                validation.error(
                    collection, path, "cuerpo", f"URL externa inválida '{target}'",
                    "usar una URL http(s) completa",
                )
            continue
        clean = target.split("#", 1)[0].split("?", 1)[0]
        if not clean:
            continue
        if clean.startswith("/"):
            relative = clean.lstrip("/")
        else:
            base = f"{collection}/{path.stem}/"
            relative = posixpath.normpath(posixpath.join(base, clean))
        candidates = [
            DOCS_DIR / relative,
            DOCS_DIR / f"{relative}.md",
            DOCS_DIR / relative / "index.md",
            CONTENT_DIR / f"{relative}.md",
            CONTENT_DIR / relative / "index.md",
        ]
        if not any(candidate.is_file() for candidate in candidates):
            validation.error(
                collection, path, "cuerpo", f"enlace interno roto '{target}'",
                "corregir la ruta o crear el contenido de destino",
            )


def main() -> int:
    validation = Validation()
    schemas = load_schemas()
    if not schemas:
        print("ERROR: no se pudo derivar ningún esquema desde admin/config.yml")
        return 1

    raw_records: dict[str, list[tuple[Path, dict, str]]] = {}
    ids: dict[str, set[str]] = {name: set() for name in schemas}
    id_sources: dict[str, dict[str, Path]] = {name: {} for name in schemas}

    # 1. Leer todos los archivos y comprobar identidad/duplicados.
    for name, schema in schemas.items():
        folder = ROOT / schema["folder"]
        validation.per_collection[name] = 0
        raw_records[name] = []
        if not folder.is_dir():
            validation.errors.append(
                f"[{name}] carpeta: no existe {folder}. Solución: crear la carpeta o corregir admin/config.yml"
            )
            continue

        for path in sorted(folder.glob("*.md")):
            validation.per_collection[name] += 1
            meta, body, error = parse_front_matter(path)
            if error:
                validation.errors.append(
                    f"[{name}/{path.name}] archivo: {error}. Solución: corregir el front matter YAML"
                )
                continue
            assert meta is not None and body is not None
            raw_records[name].append((path, meta, body))

            id_field = schema["id_field"]
            record_id = meta.get(id_field)
            if is_empty(record_id):
                validation.error(
                    name, path, id_field, "falta el identificador obligatorio",
                    f"agregar un valor único con el formato de la colección",
                )
                continue
            record_id = str(record_id).strip()

            pattern = schema["fields"].get(id_field, {}).get("pattern")
            if pattern and not re.fullmatch(pattern, record_id):
                message = schema["fields"][id_field].get("pattern_message") or pattern
                validation.error(
                    name, path, id_field,
                    f"el identificador '{record_id}' no cumple el patrón ({message})",
                    "usar el formato indicado, por ejemplo game-004",
                )

            if record_id != path.stem:
                validation.error(
                    name, path, id_field,
                    f"el identificador '{record_id}' no coincide con el nombre del archivo '{path.stem}'",
                    f"renombrar el archivo a '{record_id}.md' o corregir el identificador",
                )

            if record_id in ids[name]:
                first = id_sources[name].get(record_id)
                validation.error(
                    name, path, id_field,
                    f"identificador duplicado '{record_id}' (ya usado en {first.name if first else 'otro archivo'})",
                    "asignar el siguiente identificador libre y renombrar el archivo",
                )
            else:
                ids[name].add(record_id)
                id_sources[name][record_id] = path

            if meta.get("provisional") is True:
                validation.provisional += 1

    # 2. Validar campos, tipos, fechas, URLs, medios y relaciones.
    for name, schema in schemas.items():
        for path, meta, body in raw_records.get(name, []):
            allowed_fields = set(schema["fields"])
            for key in meta:
                if key not in allowed_fields:
                    validation.warning(
                        name, path, key,
                        "campo no declarado en admin/config.yml; el sitio lo ignora",
                        "eliminarlo o agregarlo a la colección y al hook si debe procesarse",
                    )

            for field_name, spec in schema["fields"].items():
                if field_name == "body":
                    continue
                value = meta.get(field_name)
                if is_empty(value):
                    if spec["required"]:
                        validation.error(
                            name, path, field_name, "campo obligatorio ausente o vacío",
                            "completar el campo desde Decap CMS",
                        )
                    continue

                widget = spec["widget"]
                if widget == "boolean":
                    if not isinstance(value, bool):
                        validation.error(
                            name, path, field_name,
                            f"se esperaba un booleano y se recibió {type(value).__name__}",
                            "usar true o false sin comillas",
                        )
                    continue

                if widget == "number":
                    if isinstance(value, bool) or not isinstance(value, int):
                        validation.error(
                            name, path, field_name,
                            f"se esperaba un número entero y se recibió {type(value).__name__}",
                            "escribir el número sin comillas",
                        )
                    else:
                        if spec.get("min") is not None and value < spec["min"]:
                            validation.error(
                                name, path, field_name, f"valor {value} menor que el mínimo {spec['min']}",
                                "usar un valor dentro del rango permitido",
                            )
                        if spec.get("max") is not None and value > spec["max"]:
                            validation.error(
                                name, path, field_name, f"valor {value} mayor que el máximo {spec['max']}",
                                "usar un valor dentro del rango permitido",
                            )
                    continue

                if widget == "select":
                    if value not in spec["options"]:
                        validation.error(
                            name, path, field_name,
                            f"valor '{value}' no permitido; opciones: {', '.join(map(str, spec['options']))}",
                            "elegir una opción válida del selector",
                        )
                    continue

                if widget == "datetime":
                    if parse_date(value) is None:
                        validation.error(
                            name, path, field_name,
                            f"fecha inválida '{value}'",
                            "usar una fecha real en formato YYYY-MM-DD",
                        )
                    continue

                if widget == "image":
                    if not isinstance(value, str):
                        validation.error(
                            name, path, field_name, "la ruta de imagen debe ser texto",
                            "seleccionar una imagen desde el panel",
                        )
                        continue
                    candidate = media_path(value)
                    if candidate is not None and not candidate.is_file():
                        validation.error(
                            name, path, field_name,
                            f"la imagen no existe en docs/{candidate.relative_to(DOCS_DIR).as_posix()}",
                            "subir la imagen o corregir la ruta",
                        )
                    continue

                if widget == "list":
                    if not isinstance(value, list):
                        validation.error(
                            name, path, field_name,
                            f"se esperaba una lista y se recibió {type(value).__name__}",
                            "usar una lista YAML con un elemento por línea",
                        )
                        continue
                    for item in value:
                        if not isinstance(item, str) or not item.strip():
                            validation.error(
                                name, path, field_name,
                                f"elemento de lista inválido: {item!r}",
                                "usar textos no vacíos",
                            )
                        elif field_name == "links" and not validate_url(item):
                            validation.error(
                                name, path, field_name,
                                f"enlace inválido '{item}'",
                                "usar una URL http(s) completa",
                            )
                    continue

                if widget == "relation":
                    if spec["multiple"]:
                        if not isinstance(value, list):
                            validation.error(
                                name, path, field_name,
                                f"se esperaba una lista de relaciones y se recibió {type(value).__name__}",
                                "seleccionar uno o más registros en el panel",
                            )
                            continue
                        for item in value:
                            if not isinstance(item, str) or not item.strip():
                                validation.error(
                                    name, path, field_name,
                                    f"relación inválida: {item!r}",
                                    "seleccionar un registro existente",
                                )
                                continue
                            target_collection = spec["relation_collection"]
                            if target_collection and item not in ids.get(target_collection, set()):
                                validation.error(
                                    name, path, field_name,
                                    f"referencia inexistente '{item}' en {target_collection}",
                                    "seleccionar un registro existente o crear el registro referenciado",
                                )
                    else:
                        if not isinstance(value, str):
                            validation.error(
                                name, path, field_name,
                                f"se esperaba un identificador de relación y se recibió {type(value).__name__}",
                                "seleccionar un registro existente",
                            )
                            continue
                        target_collection = spec["relation_collection"]
                        if target_collection and value not in ids.get(target_collection, set()):
                            validation.error(
                                name, path, field_name,
                                f"referencia inexistente '{value}' en {target_collection}",
                                "seleccionar un registro existente o crear el registro referenciado",
                            )
                    continue

                # Widgets de texto (string, text, markdown fuera del cuerpo).
                if not isinstance(value, str):
                    validation.error(
                        name, path, field_name,
                        f"se esperaba texto y se recibió {type(value).__name__}",
                        "escribir el valor como texto",
                    )
                    continue

                if spec["pattern"] and not re.fullmatch(spec["pattern"], value):
                    message = spec["pattern_message"] or spec["pattern"]
                    validation.error(
                        name, path, field_name,
                        f"el valor '{value}' no cumple el patrón ({message})",
                        "corregir el formato del campo",
                    )

                if field_name in ("start_time", "end_time"):
                    if value.strip().lower() in ("none", "null", "~"):
                        validation.error(
                            name, path, field_name,
                            "valor nulo literal 'None'",
                            "dejar el campo vacío o eliminarlo del front matter",
                        )
                    elif not TIME_RE.fullmatch(value.strip()):
                        validation.error(
                            name, path, field_name,
                            f"hora inválida '{value}'",
                            "usar formato HH:MM de 24 horas, por ejemplo 09:30",
                        )

                if field_name in ("fuente_url", "video_url") and not validate_url(value):
                    validation.error(
                        name, path, field_name,
                        f"URL inválida '{value}'",
                        "usar una URL http(s) completa",
                    )

            if not body.strip():
                validation.warning(
                    name, path, "cuerpo",
                    "el cuerpo Markdown está vacío",
                    "agregar contenido al cuerpo de la ficha",
                )
            if "body" in meta:
                validation.warning(
                    name, path, "body",
                    "el cuerpo aparece dentro del front matter",
                    "mover el texto al cuerpo Markdown posterior al delimitador ---",
                )
            validate_body_links(validation, name, path, body)

    # 3. Resumen.
    total_files = sum(validation.per_collection.values())
    print("=" * 74)
    print("LUDATAM - VALIDACIÓN INTEGRAL DE CONTENIDOS")
    print("=" * 74)
    for name, count in validation.per_collection.items():
        print(f"  {name:<15} {count} archivo(s)")
    print(f"  {'Total':<15} {total_files} archivo(s)")
    print(f"  {'Provisionales':<15} {validation.provisional}")
    print()

    if validation.warnings:
        print(f"ADVERTENCIAS ({len(validation.warnings)}):")
        for warning in validation.warnings:
            print(f"  - {warning}")
        print()

    if validation.errors:
        print(f"ERRORES ({len(validation.errors)}):")
        for error in validation.errors:
            print(f"  - {error}")
        print()
        print(
            f"RESULTADO: FALLÓ - {len(validation.errors)} error(es), "
            f"{len(validation.warnings)} advertencia(s)"
        )
        return 1

    print(
        f"RESULTADO: OK - {total_files} archivo(s) válidos, "
        f"0 errores, {len(validation.warnings)} advertencia(s)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
