"""Loopback-only Ollama gateway for Open WebUI."""

import argparse
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit

from operating_policy import settings
from ram_admission import memory_decision, record


READ_ROUTES = {'/api/tags', '/api/ps', '/api/version', '/v1/models', '/'}
METADATA_ROUTES = {'/api/show'}
INFERENCE_ROUTES = {
    '/api/chat', '/api/generate', '/api/embed', '/api/embeddings',
    '/v1/chat/completions', '/v1/completions', '/v1/embeddings',
}
MAX_BODY = 32 * 1024 ** 2


class Gateway(BaseHTTPRequestHandler):
    def error_json(self, status, message):
        payload = json.dumps({'error': message}).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path not in READ_ROUTES:
            return self.error_json(404, 'Unsupported Ollama route')
        self.forward()

    def do_POST(self):
        if urlsplit(self.path).path != self.path or self.path not in (
            METADATA_ROUTES | INFERENCE_ROUTES
        ):
            return self.error_json(404, 'Unsupported Ollama route')
        try:
            length = int(self.headers.get('Content-Length', ''))
        except ValueError:
            return self.error_json(411, 'Content-Length required')
        if self.headers.get('Transfer-Encoding') or not 0 <= length <= MAX_BODY:
            return self.error_json(413, 'Unsupported request size or encoding')
        body = self.rfile.read(length)
        if self.path in INFERENCE_ROUTES:
            try:
                floor = settings(self.server.archive).get('min_available_mib', 0)
            except (OSError, ValueError):
                return self.error_json(503, 'RAM admission settings unavailable')
            if not floor:
                return self.error_json(503, 'Set a RAM floor before running inference')
            result = memory_decision(floor)
            record(self.server.archive, 'open-webui', result)
            if not result['admitted']:
                available = result['available_mib']
                detail = f'{available} MiB available' if available is not None else 'Available RAM unknown'
                return self.error_json(503, f'{detail}. Inference needs {floor} MiB free. Retry later.')
        self.forward(body)

    def forward(self, body=None):
        upstream = HTTPConnection('127.0.0.1', self.server.ollama_port, timeout=300)
        try:
            headers = {}
            if content_type := self.headers.get('Content-Type'):
                headers['Content-Type'] = content_type
            try:
                upstream.request(self.command, self.path, body, headers)
                response = upstream.getresponse()
            except OSError:
                return self.error_json(502, 'Ollama unavailable')
            self.send_response(response.status)
            for name in ('Content-Type', 'Content-Length', 'Content-Encoding'):
                if (value := response.getheader(name)) is not None:
                    self.send_header(name, value)
            self.end_headers()
            while chunk := response.read1(65536):
                self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        finally:
            upstream.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--port', type=int, default=11435)
    parser.add_argument('--ollama-port', type=int, default=11434)
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', args.port), Gateway) as server:
        server.archive = args.archive
        server.ollama_port = args.ollama_port
        server.serve_forever()


if __name__ == '__main__':
    main()
