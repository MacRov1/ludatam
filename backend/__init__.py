# -*- coding: utf-8 -*-
"""Backend del agente LUDATAM — FASE 3 (OpenAI Responses API).

Servicio FastAPI local e independiente del proceso MkDocs.
  * Escucha en 127.0.0.1:8500.
  * Sin clave API arranca igualmente; el chat queda deshabilitado con aviso.
  * Solo LEE content/; nunca escribe estado fuera.

Ejecución:  python -m uvicorn backend.main:app --host 127.0.0.1 --port 8500
            (o start-backend.cmd)
"""

__version__ = "0.2.0-fase3"
