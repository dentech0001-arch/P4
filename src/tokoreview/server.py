"""Loopback-only desktop dashboard served by the Python standard library."""

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .downloads import download
from .jobs import Collector, read_rows

WEB = Path(__file__).with_name("web")
STATIC = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}


def selection(collector, request):
    rows = read_rows(collector.folder(request.get("demo") is True))
    products = {r["url_produk"]: r["nama_produk"] for r in rows}
    url = request.get("product")
    rating = request.get("rating")
    query = str(request.get("query", "")).casefold().strip()
    selected = [
        row for row in reversed(rows)
        if (not url or row["url_produk"] == url)
        and (not rating or (row["rating"] or "0") == rating)
        and (not query or query in row["ulasan"].casefold())
    ]
    return products, selected


def report(collector, request):
    products, rows = selection(collector, request)
    page = max(1, min(int(request.get("page", 1)), (len(rows) + 9) // 10))
    ratings = [int(r["rating"]) for r in rows if r["rating"]]
    return dict(
        products=products, rows=rows[(page - 1) * 10:page * 10], page=page, total=len(rows),
        mean=round(sum(ratings) / len(ratings), 2) if ratings else None,
        short=sum(len(r["ulasan"].split()) <= 10 for r in rows),
        repeated=len(rows) - len({r["ulasan"] for r in rows}),
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, raw, mime="application/json; charset=utf-8", code=200):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def respond(self, obj, status=200):
        self.send(json.dumps(obj, ensure_ascii=False).encode(), code=status)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.respond({}, 403)
        if self.path not in STATIC:
            return self.respond({}, 404)
        name = STATIC[self.path]
        mime = {".js": "text/javascript", ".css": "text/css", ".html": "text/html"}[Path(name).suffix]
        self.send((WEB / name).read_bytes(), mime + "; charset=utf-8")

    def do_POST(self):
        if (self.headers.get("Host") != self.server.host or
                self.headers.get("Origin") != "http://" + self.server.host or
                self.headers.get_content_type() != "application/json"):
            return self.respond({"error": "Permintaan harus berasal dari dashboard lokal."}, 403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16384:
                raise ValueError("Ukuran permintaan tidak valid.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Isi permintaan harus objek JSON.")
            jobs = self.server.jobs
            if self.path == "/api/start":
                jobs.start(data)
            elif self.path == "/api/action":
                jobs.signal(data.get("action"))
            elif self.path == "/api/rows":
                return self.respond(report(jobs, data))
            elif self.path == "/api/download":
                _, rows = selection(jobs, data)
                return self.send(*download(rows, data.get("kind")))
            elif self.path != "/api/status":
                return self.respond({}, 404)
            self.respond(jobs.status())
        except (TypeError, ValueError, OverflowError) as exc:
            self.respond({"error": str(exc)}, 400)
        except (ConnectionError, BrokenPipeError):
            pass
        except Exception as exc:
            self.respond({"error": f"Gagal memproses data lokal • {type(exc).__name__}"}, 500)


class Dashboard(ThreadingHTTPServer):
    def __init__(self, port=0, root=Path("data")):
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.jobs = Collector(root)


def serve(port=0, launch=True):
    if not 0 <= port <= 65535:
        raise ValueError("Port harus antara 0 dan 65535.")
    with Dashboard(port) as app:
        url = "http://" + app.host
        print(f"P4 • {url} • Ctrl+C untuk menutup", flush=True)
        if launch:
            threading.Timer(0.5, webbrowser.open, args=(url,)).start()
        try:
            app.serve_forever()
        except KeyboardInterrupt:
            if app.jobs.status()["busy"]:
                try:
                    app.jobs.signal("stop")
                except ValueError:
                    pass
                app.jobs.worker.join(timeout=10)
    return 0
