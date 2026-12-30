"""Local demo only. Never forward data to Gemini unless explicitly selected."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
from .parser import parse
from .engine import calculate


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, kind="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.send(
                200, Path(__file__).with_name("index.html").read_bytes(), "text/html"
            )
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/calculate":
            return self.send_error(404)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        if self.headers.get("Host") not in ("localhost:8765", "127.0.0.1:8765"):
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 16384:
                raise ValueError("Use a JSON body up to 16 KiB.")
            d = json.loads(self.rfile.read(n))
            if (
                not isinstance(d, dict)
                or set(d) - {"text", "profile", "year", "mode"}
                or ("text" in d) == ("profile" in d)
            ):
                raise ValueError(
                    "Supply either text or a structured profile, plus year and optional mode."
                )
            p = parse(d["text"]) if "text" in d else d["profile"]
            out = calculate(p, d.get("year"), d.get("mode", "hand"))
            if "error" in out:
                raise RuntimeError("Invalid Gemini response.")
            self.send(200, json.dumps(dict(profile=p, **out), default=str).encode())
        except (ValueError, RecursionError) as e:
            self.send(422, json.dumps(dict(question=str(e))).encode())
        except (OSError, RuntimeError):
            self.send(
                502,
                b'{"error":"Gemini unavailable or invalid output. Check configuration and quota."}',
            )


def serve():
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        print("Open http://127.0.0.1:8765", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
