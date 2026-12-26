"""Exercise actual HTTP parsing and routing with in-memory request streams."""
from io import BytesIO
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop'))
from engine import Encoder, Library
import localweb


class Request:
    def __init__(self, raw):
        self.raw = raw
        self.response = BytesIO()

    def makefile(self, mode, *args):
        return BytesIO(self.raw)

    def sendall(self, data):
        self.response.write(data)


class LocalApps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        library = Library(ROOT / 'examples', Encoder())
        library.refresh()
        cls.handlers = {}
        for app, port in localweb.PORTS.items():
            with patch.object(localweb, 'ThreadingHTTPServer') as server, patch.object(localweb, 'Thread'):
                localweb.service(app, library)
                address, handler = server.call_args.args
                assert address == ('127.0.0.1', port)
                cls.handlers[app] = handler

    def request(self, path, app='warren', method='GET', body=b'', origin=None, host=None, site=None):
        expected = '127.0.0.1:' + str(localweb.PORTS[app])
        header = f'{method} {path} HTTP/1.0\r\nHost: {host or expected}\r\n'
        if origin:
            header += f'Origin: {origin}\r\n'
        if site:
            header += f'Sec-Fetch-Site: {site}\r\n'
        header += f'Content-Length: {len(body)}\r\nContent-Type: application/json\r\n\r\n'
        request = Request(header.encode() + body)
        self.handlers[app](request, ('127.0.0.1', 1234), None)
        head, data = request.response.getvalue().split(b'\r\n\r\n', 1)
        return int(head.split()[1]), head, data

    def test_apps_are_separate(self):
        for app in self.handlers:
            code, header, body = self.request('/', app=app)
            self.assertEqual(code, 200)
            self.assertIn(b"connect-src 'self' blob: data:", header)
            self.assertIn(b"frame-ancestors 'none'", header)
            self.assertNotIn(b'Access-Control-Allow-Origin', header)
            self.assertIn(b'<title>', body)
        self.assertEqual(self.request('/document/Welcome.md', app='still')[0], 404)
        self.assertEqual(self.request('/document/Welcome.md')[0], 200)
        self.assertEqual(self.request('/document/..%2Fdesktop%2Fdesk.py')[0], 404)

    def test_reject_foreign_origins_and_host(self):
        for kwargs in [{'origin': 'https://example.org'}, {'site': 'cross-site'},
                       {'origin': 'http://127.0.0.1:8411'}, {'host': 'unrelated.local'}]:
            self.assertEqual(self.request('/document/Field-notes.md', **kwargs)[0], 403)
        self.assertEqual(self.request('/search', method='POST', body=b'{}')[0], 403)

    def test_search_only_with_valid_input(self):
        def search(data):
            return self.request('/search', method='POST', body=data, origin='http://127.0.0.1:8412')
        code, _, data = search(b'{"q":"trees"}')
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)['hits'][0]['name'], 'Field-notes.md')
        for bad in [b'', b'{}', b'not JSON', b'{"q":8}', b'x' * 8193]:
            self.assertEqual(search(bad)[0], 400)
