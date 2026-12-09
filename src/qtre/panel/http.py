"""Base de handler HTTP (stdlib) para as funções Python da Vercel em api/."""

import json
from http.server import BaseHTTPRequestHandler


class Base(BaseHTTPRequestHandler):
    def reply(self, status: int, out: dict) -> None:
        body = json.dumps(out).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)
