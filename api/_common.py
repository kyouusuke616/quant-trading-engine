"""Ponte entre funções da Vercel e qtre.panel.api (stdlib)."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from qtre.panel import api  # noqa: E402

__all__ = ["Base", "api", "parse_qs", "urlparse", "json"]


class Base(BaseHTTPRequestHandler):
    def reply(self, status, out):
        body = json.dumps(out).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)
