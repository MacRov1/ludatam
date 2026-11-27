# -*- coding: utf-8 -*-
"""Fuente de conocimiento del agente LUDATAM.

El índice se DERIVA de los archivos Markdown/YAML existentes en content/ y no
es una segunda fuente de verdad: nunca se escribe, nunca se muestra editable.

Reutilización (decisión de diseño):
  La carga canónica usa el hook real del proyecto, hooks/ludatam.py
  (`_load_records`, `RECORDS`, `BY_ID`), para no duplicar la interpretación de
  front matter, URLs y relaciones. Este módulo solo agrega:
    * un preescaneo de diagnóstico (registros malformados -> advertencias),
    * la vista derivada con banderas de confianza y campos por herramienta.
"""

from __future__ import annotations

import logging
import re
import sys
from pathlib import Path

import yaml

from .config import CONTENT_DIR, PROJECT_ROOT

logger = logging.getLogger("ludatam.backend.knowledge")

# Permite importar hooks/ludatam.py desde la raíz del proyecto.
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Etiquetas por tipo (kind, como en hooks/ludatam.py) -> datos de presentación.
KIND_INFO = {
    "edition": {"label": "Edición", "url_prefix": "/ediciones/"},
    "game": {"label": "Juego", "url_prefix": "/juegos/"},
    "activity": {"label": "Actividad", "url_prefix": "/actividades/"},
    "participant": {"label": "Participante", "url_prefix": "/participantes/"},
    "conference": {"label": "Conferencia", "url_prefix": "/conferencias/"},
    "news": {"label": "Novedad", "url_prefix": "/novedades/"},
}

FrontMatterIssue = dict


class KnowledgeIndex:
    """Vista derivada, de solo lectura, sobre content/."""

    def __init__(self) -> None:
        self._issues: list[FrontMatterIssue] = []
        self._records: dict[str, list[dict]] = {}
        self._by_id: dict[str, dict[str, dict]] = {}
        self.loaded_ok = False
        self.load()

    # ------------------------------------------------------------------
    # Carga y diagnóstico
    # ------------------------------------------------------------------
    def load(self) -> None:
        """Recarga el índice derivado desde content/ (solo lectura)."""
        self._issues = []
        self._scan_issues()
        try:
            import hooks.ludatam as ludatam_hook

            ludatam_hook._load_records()
            self._records = dict(ludatam_hook.RECORDS)
            self._by_id = dict(ludatam_hook.BY_ID)
            self.loaded_ok = True
        except Exception as exc:  # pragma: no cover - protección de arranque
            logger.error("No se pudo cargar hooks.ludatam: %s", exc)
            self._records = {}
            self._by_id = {}
            self.loaded_ok = False
        logger.info(
            "Índice derivado cargado: %s",
            ", ".join(f"{k}={len(v)}" for k, v in self._records.items()),
        )

    def _scan_issues(self) -> None:
        """Detecta registros malformados y los reporta (no los omite en silencio)."""
        if not CONTENT_DIR.is_dir():
            self._issues.append({"nivel": "error", "mensaje": f"No existe {CONTENT_DIR}"})
            return
        for collection_dir in sorted(p for p in CONTENT_DIR.iterdir() if p.is_dir()):
            for path in sorted(collection_dir.glob("*.md")):
                rel = f"content/{collection_dir.name}/{path.name}"
                try:
                    text = path.read_text(encoding="utf-8")
                except OSError as exc:
                    self._issues.append({"nivel": "error", "mensaje": f"{rel}: no legible ({exc})"})
                    continue
                match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
                if not match:
                    self._issues.append({"nivel": "error", "mensaje": f"{rel}: sin front matter ---"});
                    continue
                try:
                    meta = yaml.safe_load(match.group(1))
                except yaml.YAMLError as exc:
                    self._issues.append({"nivel": "error", "mensaje": f"{rel}: YAML inválido ({exc})"})
                    continue
                if not isinstance(meta, dict):
                    self._issues.append({"nivel": "error", "mensaje": f"{rel}: front matter no es un mapa"})
                    continue
                id_field = {
                    "ediciones": "edition_id", "juegos": "game_id", "participantes": "participant_id",
                    "actividades": "activity_id", "conferencias": "conference_id", "novedades": "news_id",
                }.get(collection_dir.name)
                if id_field and not meta.get(id_field):
                    self._issues.append({"nivel": "advertencia", "mensaje": f"{rel}: falta {id_field}"})
                if "provisional" not in meta:
                    self._issues.append({"nivel": "advertencia", "mensaje": f"{rel}: no declara 'provisional'"})

    # ------------------------------------------------------------------
    # Accesos básicos
    # ------------------------------------------------------------------
    @property
    def issues(self) -> list[FrontMatterIssue]:
        return list(self._issues)

    def counts(self) -> dict[str, int]:
        return {kind: len(items) for kind, items in self._records.items()}

    def total(self) -> int:
        return sum(len(v) for v in self._records.values())

    def trusted_label(self, meta: dict) -> str:
        """Oficial | provisional | demostración."""
        if meta.get("demo"):
            return "demostración"
        if meta.get("provisional"):
            return "provisional"
        return "oficial"

    def url_of(self, record: dict) -> str:
        prefix = KIND_INFO[record["kind"]]["url_prefix"]
        return f"{prefix}{record['stem']}/"

    def title_of(self, record: dict) -> str:
        meta = record["meta"]
        return str(meta.get("title") or meta.get("name") or record["id"])

    def text_of(self, record: dict) -> str:
        meta = record["meta"]
        for key in ("description", "bio", "content"):
            if meta.get(key):
                return re.sub(r"\s+", " ", str(meta[key])).strip()
        return re.sub(r"\s+", " ", record.get("body", "")).strip()

    def get(self, kind: str, record_id: str) -> dict | None:
        return self._by_id.get(kind, {}).get(str(record_id))

    def all(self, kind: str) -> list[dict]:
        return list(self._records.get(kind, []))

    # ------------------------------------------------------------------
    # Vistas derivadas por herramienta
    # ------------------------------------------------------------------
    def editions(self, estado: str | None = None, year: int | None = None) -> list[dict]:
        out = []
        for record in self.all("edition"):
            meta = record["meta"]
            if estado and str(meta.get("status")) != estado:
                continue
            if year and int(meta.get("year", 0)) != year:
                continue
            out.append({
                "id": record["id"],
                "titulo": self.title_of(record),
                "anio": meta.get("year"),
                "fecha": meta.get("date"),
                "estado": meta.get("status"),
                "confianza": self.trusted_label(meta),
                "url": self.url_of(record),
                "resumen": self.text_of(record)[:300],
            })
        out.sort(key=lambda item: str(item.get("anio") or 0), reverse=True)
        return out

    def sessions(self, edition_id: str | None = None) -> list[dict]:
        out = []
        for record in self.all("activity"):
            meta = record["meta"]
            if not meta.get("schedule_date"):
                continue
            edition = self.get("edition", str(meta.get("edition", "")))
            if edition_id and str(meta.get("edition")) != edition_id:
                continue
            out.append({
                "id": record["id"],
                "titulo": self.title_of(record),
                "fecha": str(meta.get("schedule_date")),
                "inicio": str(meta.get("start_time") or ""),
                "fin": str(meta.get("end_time") or ""),
                "duracion": str(meta.get("duration") or ""),
                "tipo": str(meta.get("type") or ""),
                "lugar": str(meta.get("venue") or ""),
                "participantes": [
                    self.title_of(p) if p else str(pid)
                    for pid in (meta.get("participants") or [])
                    if (p := self.get("participant", str(pid)))
                ],
                "confianza": self.trusted_label(meta),
                "url": self.url_of(record),
                "resumen": self.text_of(record)[:300],
            })
        out.sort(key=lambda item: (item["fecha"], item["inicio"]))
        return out

    def participants(self, country: str | None = None) -> list[dict]:
        out = []
        for record in self.all("participant"):
            meta = record["meta"]
            if country and str(meta.get("country", "")).lower() != country.lower():
                continue
            related = []
            for kind in ("activity", "conference"):
                for other in self.all(kind):
                    if record["id"] in [str(v) for v in (other["meta"].get("participants") or [])]:
                        related.append({"id": other["id"], "titulo": self.title_of(other),
                                        "url": self.url_of(other),
                                        "confianza": self.trusted_label(other["meta"])})
            out.append({
                "id": record["id"],
                "nombre": self.title_of(record),
                "pais": str(meta.get("country") or ""),
                "afiliacion": str(meta.get("affiliation") or ""),
                "confianza": self.trusted_label(meta),
                "url": self.url_of(record),
                "resumen": self.text_of(record)[:300],
                "relacionado": related,
            })
        return out

    def games(self) -> list[dict]:
        out = []
        for record in self.all("game"):
            meta = record["meta"]
            edition = self.get("edition", str(meta.get("edition", "")))
            out.append({
                "id": record["id"],
                "titulo": self.title_of(record),
                "categoria": str(meta.get("category") or ""),
                "edition": str(meta.get("edition") or ""),
                "edition_titulo": self.title_of(edition) if edition else None,
                "creador": str(meta.get("creator") or ""),
                "confianza": self.trusted_label(meta),
                "url": self.url_of(record),
                "resumen": self.text_of(record)[:300],
            })
        return out

    def conferences(self) -> list[dict]:
        out = []
        for record in self.all("conference"):
            meta = record["meta"]
            edition = self.get("edition", str(meta.get("edition", "")))
            out.append({
                "id": record["id"],
                "titulo": self.title_of(record),
                "ponente": str(meta.get("speaker") or ""),
                "duracion": str(meta.get("duration") or ""),
                "temas": [str(t) for t in (meta.get("topics") or [])],
                "video_url": str(meta.get("video_url") or ""),
                "edition_titulo": self.title_of(edition) if edition else None,
                "confianza": self.trusted_label(meta),
                "url": self.url_of(record),
                "resumen": self.text_of(record)[:300],
            })
        return out

    # ------------------------------------------------------------------
    # Búsqueda por palabras clave
    # ------------------------------------------------------------------
    @staticmethod
    def _normalize(value: str) -> str:
        return (
            str(value or "")
            .lower()
            .replace("á", "a").replace("é", "e").replace("í", "i")
            .replace("ó", "o").replace("ú", "u").replace("ü", "u").replace("ñ", "n")
        )

    def _record_tokens(self, record: dict) -> str:
        meta = record["meta"]
        parts = [self.title_of(record), self.text_of(record)]
        for key in ("category", "type", "venue", "topics", "country", "affiliation", "speaker", "status", "year", "edition"):
            value = meta.get(key)
            if isinstance(value, list):
                parts.extend(str(v) for v in value)
            elif value is not None:
                parts.append(str(value))
        participant_names = [
            self.title_of(p) for pid in (meta.get("participants") or [])
            if (p := self.get("participant", str(pid)))
        ]
        parts.extend(participant_names)
        return self._normalize(" ".join(parts))

    def search(self, query: str, kind: str | None = None, limit: int = 8) -> list[dict]:
        tokens = [t for t in self._normalize(query).split() if len(t) >= 3]
        if not tokens:
            return []
        results = []
        for current_kind, records in self._records.items():
            if kind and current_kind != kind:
                continue
            for record in records:
                hay = self._record_tokens(record)
                score = sum(1 for token in tokens if token in hay)
                if score == 0:
                    continue
                results.append((score, record))
        results.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
        out = []
        for _, record in results[:limit]:
            out.append({
                "id": record["id"],
                "tipo": KIND_INFO[record["kind"]]["label"],
                "kind": record["kind"],
                "titulo": self.title_of(record),
                "extracto": self.text_of(record)[:200],
                "confianza": self.trusted_label(record["meta"]),
                "url": self.url_of(record),
            })
        return out

    def activity(self, record_id: str) -> dict | None:
        """Detalle de una actividad por ID (para agenda e ICS)."""
        record = self.get("activity", str(record_id))
        if not record:
            return None
        meta = record["meta"]
        edition = self.get("edition", str(meta.get("edition", "")))
        return {
            "id": record["id"],
            "titulo": self.title_of(record),
            "fecha": str(meta.get("schedule_date") or ""),
            "inicio": str(meta.get("start_time") or ""),
            "fin": str(meta.get("end_time") or ""),
            "duracion": str(meta.get("duration") or ""),
            "tipo": str(meta.get("type") or ""),
            "lugar": str(meta.get("venue") or ""),
            "edition_titulo": self.title_of(edition) if edition else None,
            "confianza": self.trusted_label(meta),
            "url": self.url_of(record),
        }


_INDEX: KnowledgeIndex | None = None


def get_index() -> KnowledgeIndex:
    global _INDEX
    if _INDEX is None:
        _INDEX = KnowledgeIndex()
    return _INDEX


def reload_index() -> KnowledgeIndex:
    global _INDEX
    _INDEX = KnowledgeIndex()
    return _INDEX
