"""Servidor local do painel (stdlib). Uso: python -m qtre.panel.server"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from qtre.panel import api

STATIC = Path(__file__).resolve().parents[3] / "public"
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
        if url.path in ("/api/ticker", "/api/fixtures"):
            if url.path == "/api/fixtures":
                status, out = api.safe(api.fixtures)
            else:
                status, out = api.safe(api.ticker, parse_qs(url.query).get("symbol", [""])[0])
            return self._send(status, json.dumps(out).encode(), "application/json")
        name = "index.html" if url.path == "/" else url.path.lstrip("/")
        path = (STATIC / name).resolve()
        if path.parent != STATIC.resolve() or not path.is_file():
            return self._send(404, b"not found", "text/plain")
        self._send(200, path.read_bytes(), TYPES.get(path.suffix, "application/octet-stream"))

    def do_POST(self) -> None:  # noqa: N802
        if urlparse(self.path).path != "/api/simulate":
            return self._send(404, b"not found", "text/plain")
        size = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(min(size, 4096)) or b"{}")
        except ValueError:
            payload = None
        status, out = api.safe(api.simulate, payload)
        self._send(status, json.dumps(out).encode(), "application/json")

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
