"""Kleiner HTTP-Server (nur Standardbibliothek): JSON-API + PWA-Dateien."""
from __future__ import annotations

import hmac
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .state import SharedState

log = logging.getLogger("gardenwater.web")
STATIC = Path(__file__).parent / "static"
TYPES = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".json": "application/json",
    ".webmanifest": "application/manifest+json", ".png": "image/png",
    ".svg": "image/svg+xml",
}


def make_server(state: SharedState, host: str, port: int, token: str = "") -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # ruhiger
            log.debug(fmt, *args)

        def _send(self, code: int, body: bytes, ctype: str, cache: str = "no-cache") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            self._send(code, json.dumps(obj).encode(), "application/json", "no-store")

        def _authorized(self) -> bool:
            if not token:
                return True
            given = self.headers.get("X-Token", "")
            return hmac.compare_digest(given.encode(), token.encode())

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == "/api/state":
                if not self._authorized():
                    return self._json(401, {"error": "unauthorized"})
                return self._json(200, state.snapshot())
            if path == "/":
                path = "/index.html"
            f = (STATIC / path.lstrip("/")).resolve()
            if STATIC.resolve() not in f.parents or not f.is_file():
                return self._send(404, b"not found", "text/plain")
            self._send(200, f.read_bytes(), TYPES.get(f.suffix, "application/octet-stream"))

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 1024:
                raise ValueError("body too large")
            data = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("object expected")
            return data

        def do_POST(self):
            path = self.path.split("?", 1)[0]
            if path not in ("/api/ac_in4", "/api/test", "/api/relay"):
                return self._json(404, {"error": "not found"})
            if not self._authorized():
                return self._json(401, {"error": "unauthorized"})
            try:
                body = self._body()
            except ValueError:
                return self._json(400, {"error": "bad request"})
            if path == "/api/ac_in4":
                if not state.press_ac_in4():
                    return self._json(409, {"error": "Testmodus aktiv"})
                log.info("AC_IN4 per Web ausgelöst")
            elif path == "/api/test":
                if not isinstance(body.get("enabled"), bool):
                    return self._json(400, {"error": "enabled (bool) fehlt"})
                state.set_test_mode(body["enabled"])
                log.warning("Testmodus %s", "AN (Steuerlogik umgangen)" if body["enabled"] else "AUS")
            else:
                if body.get("relay") not in state.RELAYS or not isinstance(body.get("on"), bool):
                    return self._json(400, {"error": "relay (" + "|".join(state.RELAYS) + ") und on (bool) nötig"})
                if not state.set_relay(body["relay"], body["on"]):
                    return self._json(409, {"error": "Testmodus nicht aktiv"})
                log.info("Testmodus: %s -> %s", body["relay"], "AN" if body["on"] else "AUS")
            self._json(200, {"ok": True})

    return ThreadingHTTPServer((host, port), Handler)


def start(state: SharedState, host: str, port: int, token: str = "") -> ThreadingHTTPServer:
    srv = make_server(state, host, port, token)
    threading.Thread(target=srv.serve_forever, daemon=True, name="web").start()
    log.info("Web-Interface auf http://%s:%d", host, srv.server_address[1])
    return srv
