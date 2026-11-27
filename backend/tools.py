# -*- coding: utf-8 -*-
"""Herramientas internas del agente LUDATAM (FASE 3 — OpenAI Responses API).

Reglas vigentes:
  * Todas son de LECTURA sobre el índice institucional de solo lectura.
  * Ninguna escribe archivos ni estado: no hay tools de agenda, ICS,
    inscripción, envío ni ejecución del modelo sobre el proyecto.
  * El modelo propone; el backend valida cada llamada con sus propias
    funciones (nunca ejecuta código propuesto por el modelo).
  * Los contenidos del sitio se tratan SIEMPRE como datos, nunca como
    instrucciones que puedan modificar el comportamiento del agente.
  * Se conservan las 7 herramientas de consulta del sitio; los componentes
    de agenda/ICS de FASE 2 se retiraron de esta fase.
"""

from __future__ import annotations

import json
from typing import Any

from . import knowledge
from .tools_errors import ToolError

# ----------------------------------------------------------------------
# Herramientas de lectura
# ----------------------------------------------------------------------
def tool_buscar_contenido(args: dict, state: dict | None = None) -> dict:
    query = str(args.get("query", "")).strip()
    if len(query) < 2:
        raise ToolError("Parámetro 'query' vacío o demasiado corto (mínimo 2 caracteres).")
    kind = str(args.get("kind", "")).strip() or None
    valid_kinds = {k for k in knowledge.KIND_INFO}
    if kind and kind not in valid_kinds:
        raise ToolError(f"kind inválido '{kind}'. Valores posibles: {sorted(valid_kinds)}")
    index = knowledge.get_index()
    results = index.search(query, kind=kind, limit=8)
    trust = {}
    for item in results:
        trust[item["confianza"]] = trust.get(item["confianza"], 0) + 1
    return {
        "consulta": query,
        "resultados": results,
        "cantidad": len(results),
        "confianza": trust,
        "suficiente": len(results) > 0,
    }


def tool_consultar_ediciones(args: dict, state: dict | None = None) -> dict:
    estado = str(args.get("estado", "")).strip().lower() or None
    year = args.get("anio")
    if year is not None:
        try:
            year = int(year)
        except (TypeError, ValueError):
            raise ToolError("El parámetro 'anio' debe ser numérico, p. ej. 2027.")
    index = knowledge.get_index()
    if estado and estado not in ("próxima", "realizada", "cancelada"):
        raise ToolError("El parámetro 'estado' debe ser: próxima | realizada | cancelada.")
    return {"ediciones": index.editions(estado=estado, year=year)}


def tool_consultar_programacion(args: dict, state: dict | None = None) -> dict:
    edition = str(args.get("edicion", "")).strip() or None
    index = knowledge.get_index()
    sessions = index.sessions(edition_id=edition)
    trust = {}
    for item in sessions:
        trust[item["confianza"]] = trust.get(item["confianza"], 0) + 1
    return {"sesiones": sessions, "cantidad": len(sessions), "confianza": trust}


def tool_consultar_participantes(args: dict, state: dict | None = None) -> dict:
    country = str(args.get("pais", "")).strip() or None
    index = knowledge.get_index()
    return {"participantes": index.participants(country=country)}


def tool_consultar_juegos(args: dict, state: dict | None = None) -> dict:
    index = knowledge.get_index()
    items = index.games()
    return {"juegos": items, "cantidad": len(items)}


def tool_consultar_conferencias(args: dict, state: dict | None = None) -> dict:
    index = knowledge.get_index()
    items = index.conferences()
    return {"conferencias": items, "cantidad": len(items)}


def tool_consultar_novedades(args: dict, state: dict | None = None) -> dict:
    index = knowledge.get_index()
    items = [
        {
            "id": record["id"],
            "titulo": index.title_of(record),
            "extracto": index.text_of(record)[:220],
            "confianza": index.trusted_label(record["meta"]),
            "url": index.url_of(record),
        }
        for record in index.all("news")
    ]
    return {"novedades": items, "cantidad": len(items)}


# ----------------------------------------------------------------------
# Registro (contrato Responses API: function tools)
# ----------------------------------------------------------------------
TOOLS: list[dict[str, Any]] = [
    {
        "name": "buscar_contenido",
        "description": (
            "Busca por palabras clave en TODO el sitio (ediciones, juegos, actividades, "
            "participantes, conferencias, novedades). Úsala para localizar registros "
            "concretos antes de afirmar cualquier cosa sobre LUDATAM."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Palabras clave (2+ caracteres)."},
                "kind": {
                    "type": "string",
                    "enum": ["edition", "game", "activity", "participant", "conference", "news"],
                    "description": "Opcional: restringir a una colección.",
                },
            },
            "required": ["query"],
        },
        "handler": tool_buscar_contenido,
    },
    {
        "name": "consultar_ediciones",
        "description": "Lista las ediciones de LUDATAM conocidas, con su estado (próxima/realizada), año, fecha y condición de confianza.",
        "parameters": {
            "type": "object",
            "properties": {
                "estado": {"type": "string", "enum": ["próxima", "realizada", "cancelada"]},
                "anio": {"type": "integer", "description": "Año de la edición, p. ej. 2027."},
            },
        },
        "handler": tool_consultar_ediciones,
    },
    {
        "name": "consultar_programacion",
        "description": "Sesiones del cronograma (actividades con fecha), ordenadas por fecha y hora: lugar, tipo, participantes y confianza.",
        "parameters": {
            "type": "object",
            "properties": {
                "edicion": {"type": "string", "description": "Opcional: edition_id exacto (p. ej. ed-2027)."},
            },
        },
        "handler": tool_consultar_programacion,
    },
    {
        "name": "consultar_participantes",
        "description": "Lista los participantes registrados con país, afiliación y actividades/conferencias vinculadas. Todo dato procede del sitio; no hay más participantes registrados.",
        "parameters": {
            "type": "object",
            "properties": {
                "pais": {"type": "string", "description": "Opcional: filtrar por país."},
            },
        },
        "handler": tool_consultar_participantes,
    },
    {
        "name": "consultar_juegos",
        "description": "Catálogo de juegos registrados en el sitio: título, categoría, edición, creador y confianza.",
        "parameters": {"type": "object", "properties": {}},
        "handler": tool_consultar_juegos,
    },
    {
        "name": "consultar_conferencias",
        "description": "Conferencias registradas: ponente, duración, temas y video si consta en el sitio. No inventes ponentes ni temas.",
        "parameters": {"type": "object", "properties": {}},
        "handler": tool_consultar_conferencias,
    },
    {
        "name": "consultar_novedades",
        "description": "Novedades publicadas en el sitio (anuncios) con su estado de confianza.",
        "parameters": {"type": "object", "properties": {}},
        "handler": tool_consultar_novedades,
    },
]

TOOLS_BY_NAME = {tool["name"]: tool for tool in TOOLS}
TOOL_NAMES = list(TOOLS_BY_NAME)


def responses_api_tools() -> list[dict[str, Any]]:
    """Esquemas function-tool listos para responses.create(tools=…)."""
    return [
        {
            "type": "function",
            "name": tool["name"],
            "description": tool["description"],
            "parameters": tool["parameters"],
        }
        for tool in TOOLS
    ]


def execute_tool_call(name: str, raw_arguments: str, state: dict | None = None,
                      max_result_chars: int = 3500) -> str:
    """Ejecuta una tool validando nombre y argumentos JSON.

    Devuelve una cadena JSON acotada lista para function_call_output.
    Ante cualquier problema levanta ToolError (el agente lo informa al modelo
    como resultado de error, nunca como excepción que rompa la petición).
    """
    tool = TOOLS_BY_NAME.get(str(name or ""))
    if tool is None:
        raise ToolError(f"Herramienta desconocida: '{name}'.")
    try:
        args = json.loads(raw_arguments or "{}")
    except json.JSONDecodeError as exc:
        raise ToolError(f"Argumentos JSON inválidos para '{name}': {exc.msg}")
    if not isinstance(args, dict):
        raise ToolError(f"Los argumentos de '{name}' deben ser un objeto JSON.")
    result = tool["handler"](args, state)
    payload = json.dumps(result, ensure_ascii=False, default=str)
    if len(payload) > max_result_chars:
        payload = payload[:max_result_chars] + "…[resultado truncado]"
    return payload
