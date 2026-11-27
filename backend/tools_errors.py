# -*- coding: utf-8 -*-
"""Excepciones específicas de las herramientas del agente LUDATAM."""


class ToolError(Exception):
    """Error controlado de una herramienta: mensaje accionable para el usuario."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message
