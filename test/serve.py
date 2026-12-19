"""Serve dist/pwa at http://localhost:PORT/interactives/slitscanner/, as it
would sit on a site. localhost counts as a secure context, so the service
worker, the manifest and navigator.install() all work as on HTTPS.

    from serve import serve; base, stop = serve()      # in a test
    python3 test/serve.py                               # by hand, Ctrl+C stops
"""
import functools, http.server, pathlib, socketserver, threading

ROOT = pathlib.Path(__file__).resolve().parent.parent
PWA = ROOT / "dist" / "pwa"
PREFIX = "/interactives/slitscanner/"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".json": "application/json", ".css": "text/css; charset=utf-8", ".png": "image/png",
         ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8"}

class Handler(http.server.SimpleHTTPRequestHandler):
    root = PWA

    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(self.root), **k)

    def log_message(self, *a):
        pass

    def translate_path(self, path):
        p = path.split("?", 1)[0].split("#", 1)[0]
        if not p.startswith(PREFIX):
            return str(self.root / "__nothing__")
        return super().translate_path("/" + p[len(PREFIX):])

    def guess_type(self, path):
        return TYPES.get(pathlib.Path(path).suffix, "application/octet-stream")

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

def serve(port=0, root=None):
    handler = type("H", (Handler,), {"root": pathlib.Path(root)}) if root else Handler
    httpd = Server(("127.0.0.1", port), handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base = f"http://localhost:{httpd.server_address[1]}{PREFIX}"
    return base, httpd.shutdown

if __name__ == "__main__":
    base, stop = serve(8770)
    print("serving", base)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        stop()
