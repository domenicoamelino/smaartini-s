from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from openwebui_ollama_guard import Gateway
from operating_policy import decision, set_mode
from ram_admission import MIB, recent


class MockOllama(BaseHTTPRequestHandler):
    def do_GET(self):
        self.reply(b'{"models":[]}')

    def do_POST(self):
        self.server.calls += 1
        self.rfile.read(int(self.headers['Content-Length']))
        self.reply(b'{"done":false}\n{"done":true}\n')

    def reply(self, body):
        self.send_response(200)
        self.send_header('Content-Type', 'application/x-ndjson')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


class AdmissionTest(unittest.TestCase):
    def serve(self, handler):
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        return server

    def request(self, method, path, body=None):
        connection = HTTPConnection('127.0.0.1', self.gateway.server_port, timeout=5)
        try:
            connection.request(method, path, body, {'Content-Type': 'application/json'})
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def test_deferral_metadata_and_recovery(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        set_mode(root, 'normal', min_available_mib=8192)
        ollama = self.serve(MockOllama)
        ollama.calls = 0
        self.gateway = self.serve(Gateway)
        self.gateway.archive = root
        self.gateway.ollama_port = ollama.server_port
        with patch('resource_monitor.current_memory_headroom', return_value=4096 * MIB):
            self.assertEqual(decision(root, report_memory=True).effective_mode, 'protection')
            self.assertEqual(self.request('GET', '/api/tags')[0], 200)
            status, body = self.request('POST', '/api/chat', '{"private":"prompt"}')
            self.assertEqual(status, 503)
            self.assertIn('8192 MiB', json.loads(body)['error'])
            self.assertEqual(ollama.calls, 0)
            self.assertEqual(self.request('POST', '/api/pull', '{}')[0], 404)
            state = recent(root)
            self.assertEqual(len(state), 2)
            self.assertTrue(all(not item['admitted'] for item in state.values()))
            self.assertNotIn('private', json.dumps(state))
        with patch('resource_monitor.current_memory_headroom', return_value=8192 * MIB):
            status, body = self.request('POST', '/api/chat', '{}')
            self.assertEqual(status, 200)
            self.assertEqual(body.splitlines(), [b'{"done":false}', b'{"done":true}'])
            self.assertEqual(ollama.calls, 1)
            self.assertTrue(recent(root)['open-webui']['admitted'])
