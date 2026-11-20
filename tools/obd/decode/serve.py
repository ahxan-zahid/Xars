"""Stand-alone server for the decoder page (for use without the main dashboard).

  .venv/bin/python -m tools.obd.decode serve     → http://127.0.0.1:8051/decode/

Local only (binds 127.0.0.1). Read-only.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import api


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            self.send_response(302)
            self.send_header("Location", "/decode/")
            self.end_headers()
            return
        if u.path.startswith("/api/decode"):
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            code, data = api.handle(u.path, q)
            return self._send(code, json.dumps(data, default=str).encode(), "application/json; charset=utf-8")
        s = api.static(u.path)
        if s:
            return self._send(200, s[0], s[1])
        self._send(404, b"Not found", "text/plain")

    def do_POST(self):
        u = urlparse(self.path)
        n = min(int(self.headers.get("Content-Length") or 0), 10_000)
        code, data = api.handle_post(u.path, self.rfile.read(n), self.headers)
        self._send(code, json.dumps(data, default=str).encode(), "application/json; charset=utf-8")


def run(port=8051):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Decoder page: http://127.0.0.1:{port}/decode/   (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
