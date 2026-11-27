# -*- coding: utf-8 -*-
"""Configuración del backend del agente LUDATAM (FASE 3 — OpenAI Responses API).

Reglas sostenidas:
  * La clave OPENAI_API_KEY se lee SOLO de una variable de entorno del backend;
    nunca se escribe en disco, nunca llega al navegador.
  * Sin clave y en modo 'desactivado' (por defecto) el servicio inicia y responde
    con un mensaje honesto; JAMÁS genera respuestas falsas.
  * Sin clave, el modo 'openai' falla de forma segura (chat deshabilitado,
    mensaje accionable; el sitio sigue funcionando).
  * LUDATAM_AGENT_MOCK=1 habilita un proveedor simulado SOLO para desarrollo
    y pruebas del transporte (streaming SSE) sin créditos; está documentado y
    su presencia se reporta en /agent/status. No es para producción.
"""

from __future__ import annotations

import os
from pathlib import Path

# Rutas del proyecto (idénticas a las que usa hooks/ludatam.py)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = PROJECT_ROOT / "content"

# Red
HOST = "127.0.0.1"
PORT = int(os.environ.get("LUDATAM_BACKEND_PORT", "8500"))

# CORS restrictivo: solo el sitio local puede consultar el backend.
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "LUDATAM_ALLOWED_ORIGINS",
        "http://127.0.0.1:8000,http://localhost:8000",
    ).split(",")
    if origin.strip()
]

# URL pública del sitio para absolutizar las referencias de fuente en las respuestas.
SITE_URL = os.environ.get("LUDATAM_SITE_URL", "http://127.0.0.1:8000").rstrip("/")

# ---------------------------------------------------------------------
# OpenAI / agente
# ---------------------------------------------------------------------
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-6-luna").strip() or "gpt-6-luna"

_MODE_RAW = os.environ.get("LUDATAM_AGENT_MODE", "desactivado").strip().lower()
AGENT_MODE = _MODE_RAW if _MODE_RAW in ("desactivado", "openai") else "desactivado"
AGENT_MOCK = os.environ.get("LUDATAM_AGENT_MOCK", "").strip().lower() in ("1", "true", "yes")

# Límites de conversación y de seguridad
MAX_MESSAGE_CHARS = 500
MAX_HISTORY_MESSAGES = 12     # últimos 6 intercambios usuario/agente
MAX_HISTORY_CHARS = 6000      # tope agregado del historial enviado
MAX_OUTPUT_TOKENS = 800       # control de consumo preferente
MAX_TOOL_ROUNDS = 3           # tope de rondas de tool calling por consulta
MAX_TOOL_CALLS = 6            # tope de total de tools por consulta
REQUEST_TIMEOUT_SEC = 45
MAX_TOOL_RESULT_CHARS = 3500  # presupuesto por resultado de herramienta

# Protección de consumo por sesión (ventana deslizante en memoria)
RATE_LIMIT_MAX_REQUESTS = int(os.environ.get("LUDATAM_RATE_LIMIT", "20"))
RATE_LIMIT_WINDOW_SEC = int(os.environ.get("LUDATAM_RATE_WINDOW", "600"))
