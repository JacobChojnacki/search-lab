"""The lab on your own machine: the page plus one endpoint that runs the solvers. Standard library only."""
from __future__ import annotations

import webbrowser

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlsplit

from zto.lab.api import handle
from zto.lab.player import WEB

TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".json": "application/json"}


class Handler(BaseHTTPRequestHandler):
    lock = Lock()  # the engine keeps the last problem in memory, so requests take turns

    def _local(self) -> bool:
        """Only pages opened under this machine's own name: /api runs code, and a foreign name can be made to point here."""
        if urlsplit(f"//{self.headers.get('Host', '')}").hostname in ("127.0.0.1", "localhost", "::1"):
            return True
        self._answer(403, "text/plain", b"open the lab as http://localhost")
        return False

    def _answer(self, status, kind, body: bytes):
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        try:
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the page was closed or reloaded meanwhile

    def do_GET(self):
        if not self._local():
            return
        name = self.path.split("?")[0].lstrip("/") or "index.html"
        served = {file.name: file for file in WEB.iterdir() if file.suffix in TYPES}
        if name in served:
            self._answer(200, TYPES[served[name].suffix], served[name].read_bytes())
        else:
            self._answer(404, "text/plain", b"not found")

    def do_POST(self):
        if not self._local():
            return
        size = int(self.headers.get("Content-Length") or 0)
        # A page on another site cannot send this content type without permission, which is never given.
        if self.path != "/api" or self.headers.get("Content-Type") != "application/json" or size > 2_000_000:
            self._answer(400, "text/plain", b"bad request")
            return
        ask = self.rfile.read(size).decode("utf-8")
        with self.lock:
            self._answer(200, "application/json", handle(ask).encode())

    def log_message(self, *args):
        pass


def serve(port=8765, open_browser=True):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Search lab is running at {url}  (Ctrl+C stops it)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()
