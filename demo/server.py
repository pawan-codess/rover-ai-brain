"""Loopback-only browser demonstration of the actual offline Brain."""

import json
import secrets
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from rover import Brain, Memory

PAGE = Path(__file__).with_name('index.html').read_text(encoding='utf-8')


def serve(port: int = 8765) -> None:
    memory = Memory(':memory:')
    brain = Brain(memory)
    token = secrets.token_hex(32)

    try:
        with HTTPServer(('127.0.0.1', port), _handler(brain, token)) as server:
            print(f'ROVER demo: http://127.0.0.1:{server.server_port}', flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        memory.close()


def _handler(brain: Brain, token: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def send_data(self, status, data, kind):
            self.send_response(status)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
                self.send_error(403)
                return
            if self.path != '/':
                self.send_error(404)
                return
            self.send_data(200, PAGE.replace('TOKEN', token).encode(), 'text/html; charset=utf-8')

        def do_POST(self):
            if (
                self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}'
                or self.path != '/chat'
                or self.headers.get('X-Rover-Token') != token
            ):
                self.send_error(403)
                return
            try:
                text = _read_text(self)
            except (ValueError, KeyError, TypeError):
                self.send_error(400)
                return
            self.send_data(
                200, json.dumps({'reply': brain.respond(text)}).encode(), 'application/json'
            )

    return Handler


def _read_text(handler: BaseHTTPRequestHandler) -> str:
    length = int(handler.headers.get('Content-Length', '0'))
    if not 0 < length <= 16000:
        raise ValueError()
    text = json.loads(handler.rfile.read(length))['text']
    if not isinstance(text, str) or len(text) > 2000:
        raise ValueError()
    return text
