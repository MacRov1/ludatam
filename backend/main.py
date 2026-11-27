# -*- coding: utf-8 -*-
"""Aplicación FastAPI del agente LUDATAM — FASE 3 (OpenAI Responses API).

Endpoints:
  GET  /health            salud del servicio
  GET  /agent/status      modo actual, configuración y límites (sin secretos)
  GET  /knowledge/stats   resumen del índice institucional (diagnóstico)
  POST /agent/query       consulta completa (sin streaming)
  POST /agent/chat        consulta en STREAMING (SSE: delta|sources|done|error)

Restricciones:
  * Sin llamadas a OpenAI cuando el modo es 'desactivado' (por defecto) y
    tampoco sin clave en modo 'openai'.
  * CORS restrictivo al sitio local.
  * Rate limit por sesión en memoria para proteger el consumo.
  * Ninguna ruta escribe content/ ni estado del proyecto.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Iterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator

from . import __version__, agent, config, knowledge

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("ludatam.backend")

app = FastAPI(
    title="LUDATAM — Agente conversacional",
    description="Backend local del agente (OpenAI Responses API). Sin clave: IA deshabilitada con aviso.",
    version=__version__,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["content-type", "accept"],
)

SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{8,64}$"


# ----------------------------------------------------------------------
# Modelos de entrada
# ----------------------------------------------------------------------
class HistoryMessage(BaseModel):
    role: str = Field(pattern=r"^(user|assistant)$")
    content: str = Field(min_length=1, max_length=1000)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=config.MAX_MESSAGE_CHARS)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=config.MAX_HISTORY_MESSAGES * 2)
    session_id: str = Field(pattern=SESSION_ID_PATTERN)

    @field_validator("message")
    @classmethod
    def _message_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El mensaje está vacío")
        return cleaned


# ----------------------------------------------------------------------
# Utilidades SSE
# ----------------------------------------------------------------------
def _sse(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


# ----------------------------------------------------------------------
# Endpoints
# ----------------------------------------------------------------------
@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "ludatam-backend", "version": __version__, "port": config.PORT}


@app.get("/agent/status")
def status() -> dict:
    return agent.agent_status()


@app.get("/knowledge/stats")
def knowledge_stats() -> dict:
    index = knowledge.get_index()
    return {
        "total_registros": index.total(),
        "por_coleccion": index.counts(),
        "sesiones_programadas": len(index.sessions()),
        "advertencias_datos": index.issues,
    }


@app.post("/agent/query")
def agent_query(payload: ChatIn) -> dict:
    """Respuesta completa (sin streaming). Útil para pruebas y scripts."""
    try:
        agent.rate_limiter.check(payload.session_id)
    except agent.AgentQuotaError as exc:
        raise HTTPException(status_code=429, detail={
            "mensaje": "Has enviado demasiadas consultas seguidas. Espera unos minutos y vuelve a intentarlo.",
            "retry_after_seg": exc.retry_after,
        })
    history = [entry.model_dump() for entry in payload.history]
    try:
        return agent.run_query(payload.message, history)
    except agent.AgentUnavailableError as exc:
        logger.warning("Agente no disponible en /agent/query: %s", exc)
        return {
            "reply": "El asistente no está disponible con la configuración actual del backend.",
            "sources": [], "mode": agent.current_mode(), "model": None, "ok": False,
        }


@app.post("/agent/chat")
def agent_chat(payload: ChatIn):
    """Chat en streaming vía SSE (text/event-stream).

    Eventos: delta | sources | done | error. El navegador consume el cuerpo
    con fetch + ReadableStream; nada externo se expone al cliente.
    """
    try:
        agent.rate_limiter.check(payload.session_id)
    except agent.AgentQuotaError as exc:
        def _quota_stream() -> Iterator[str]:
            yield _sse({"type": "error",
                        "message": f"Demasiadas consultas seguidas. Espera {exc.retry_after}s e inténtalo de nuevo."})
            yield _sse({"type": "done", "mode": agent.current_mode(), "model": None, "usage": None})
        return StreamingResponse(_quota_stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    history = [entry.model_dump() for entry in payload.history]

    def _stream() -> Iterator[str]:
        try:
            for event in agent.run_conversation(payload.message, agent.sanitize_history(history)):
                yield _sse(event)
        except agent.AgentUnavailableError as exc:
            logger.warning("Agente no disponible en /agent/chat: %s", exc)
            yield _sse({"type": "error", "message": "El asistente no está disponible con la configuración actual del backend."})
            yield _sse({"type": "done", "mode": agent.current_mode(), "model": None, "usage": None})
        except Exception:  # noqa: BLE001 - nunca exponer trazas al visitante
            logger.exception("Fallo inesperado en /agent/chat")
            yield _sse({"type": "error",
                        "message": "El asistente tuvo un problema. Inténtalo de nuevo en unos minutos."})
            yield _sse({"type": "done", "mode": agent.current_mode(), "model": None, "usage": None})

    return StreamingResponse(_stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.exception_handler(ValueError)
def value_error_handler(_request, exc: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


def run() -> None:  # pragma: no cover - utilitario de arranque manual
    import uvicorn

    uvicorn.run("backend.main:app", host=config.HOST, port=config.PORT, log_level="info")


if __name__ == "__main__":  # pragma: no cover
    run()
