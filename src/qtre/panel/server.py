"""Servidor local do painel (stdlib). Uso: python -m qtre.panel.server"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from qtre.panel.market import PanelError, get_panel

STATIC = Path(__file__).parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css"}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        if url.path == "/api/ticker":
            try:
                symbol = parse_qs(url.query).get("symbol", [""])[0]
                body, status = json.dumps(get_panel(symbol)).encode(), 200
            except PanelError as exc:
                body, status = json.dumps({"error": str(exc)}).encode(), exc.status
            return self._send(status, body, "application/json")
        name = "index.html" if url.path == "/" else url.path.lstrip("/")
        path = (STATIC / name).resolve()
        if path.parent != STATIC.resolve() or not path.is_file():
            return self._send(404, b"not found", "text/plain")
        self._send(200, path.read_bytes(), TYPES.get(path.suffix, "application/octet-stream"))

    def log_message(self, *args) -> None:
        pass


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Painel em http://127.0.0.1:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
