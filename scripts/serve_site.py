#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LUDATAM - Servidor local del sitio publicado.

Sirve el contenido de site/ en 127.0.0.1:8001. El gateway (8000) lo usa como
origen para las páginas públicas y el panel. Al separar el servidor del build,
la publicación puede validar y construir sin dejar el sitio roto: site/ solo
cambia cuando el build nuevo terminó correctamente.

Uso:
    python scripts/serve_site.py --host 127.0.0.1 --port 8001
"""

from __future__ import annotations

import argparse
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "site"


class SiteHandler(SimpleHTTPRequestHandler):
    server_version = "LUDATAM/1.0"

    def end_headers(self) -> None:
        # El sitio se republica en caliente: evitar cachés intermedias.
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()

    def guess_type(self, path):
        ctype = super().guess_type(path)
        if isinstance(ctype, tuple):
            ctype = ctype[0]
        if ctype.startswith("text/") or ctype in (
            "application/javascript",
            "application/json",
            "image/svg+xml",
        ):
            return f"{ctype}; charset=utf-8"
        return ctype

    def send_error(self, code, message=None, explain=None) -> None:
        if code == 404:
            error_page = SITE_DIR / "404.html"
            if error_page.is_file():
                body = error_page.read_bytes()
                self.send_response(404, "Not Found")
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
                return
        super().send_error(code, message, explain)

    def send_head(self):
        if not (SITE_DIR / "index.html").is_file():
            self.send_error(503, "Sitio en construcción")
            return None
        return super().send_head()

    def log_message(self, format, *args) -> None:  # noqa: A002
        # El gateway ya registra las peticiones; evitar ruido duplicado.
        return


def main() -> int:
    parser = argparse.ArgumentParser(description="Sirve el sitio LUDATAM ya construido.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    if not (SITE_DIR / "index.html").is_file():
        print(
            "Aviso: site/ todavía no existe o está vacío. "
            "El publicador lo generará; mientras tanto se responderá 503.",
            flush=True,
        )

    handler = partial(SiteHandler, directory=str(SITE_DIR))
    server = ThreadingHTTPServer((args.host, args.port), handler)
    server.daemon_threads = True
    print(f"Sitio LUDATAM disponible en http://{args.host}:{args.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Servidor detenido", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
