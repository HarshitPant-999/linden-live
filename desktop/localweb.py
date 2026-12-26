"""Loopback-only app hosting with exact origins and a read-only document API."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit, unquote
import json
import mimetypes

from engine import WEB

PORTS = {"still": 8411, "warren": 8412}


def asset(folder, route):
    path = (folder / (route.removeprefix('/') or 'index.html')).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file():
        raise FileNotFoundError(route)
    mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
    if path.suffix in ('.mjs','.js'):
        mime = 'text/javascript'
    if path.suffix == '.wasm':
        mime = 'application/wasm'
    return mime, path.read_bytes()


def service(app, library):
    host = '127.0.0.1:' + str(PORTS[app])
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def valid(self):
            return (self.headers.get("Host") == host and
                    self.headers.get('Sec-Fetch-Site') not in ('cross-site','same-site') and
                    self.headers.get('Origin', 'http://'+host) == 'http://'+host)

        def reply(self, mime, payload):
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(payload)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self' data: blob:; script-src 'self' 'wasm-unsafe-eval' blob:; style-src 'self' 'unsafe-inline'; connect-src 'self' blob: data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            if not self.valid():
                return self.send_error(403)
            path = unquote(urlsplit(self.path).path)
            try:
                if app == 'warren' and path.startswith('/document/'):
                    return self.reply('text/plain; charset=utf-8', library.document(path[10:]).encode())
                self.reply(*asset(WEB/app, path))
            except (OSError, KeyError, ValueError):
                self.send_error(404)

        def do_POST(self):
            if not self.valid() or app != 'warren' or self.path != '/search' or self.headers.get('Origin') != 'http://'+host:
                return self.send_error(403)
            try:
                n = int(self.headers.get('Content-Length','0'))
                if not 1 <= n <= 8192 or self.headers.get_content_type() != 'application/json':
                    return self.send_error(400)
                q = json.loads(self.rfile.read(n))['q']
                if not isinstance(q, str) or len(q)>1600:
                    return self.send_error(400)
                hits = library.search(q)
                self.reply('application/json', json.dumps({'hits':hits}).encode())
            except (ValueError, TypeError, KeyError):
                self.send_error(400)
    server = ThreadingHTTPServer(('127.0.0.1',PORTS[app]),Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    return server
