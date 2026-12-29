import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from rover.config import Config
from rover.providers import FallbackProvider, LocalLLM, local_system_prompt, system_prompt


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.send_response(200)
        self.end_headers()
        if body['stream']:
            for text in ('Hello. ', 'Good to see you.'):
                event = {'choices': [{'delta': {'content': text}}]}
                self.wfile.write(f'data: {json.dumps(event)}\n\n'.encode())
            self.wfile.write(b'data: [DONE]\n\n')
        else:
            reply = {'choices': [{'message': {'content': 'Hello.'}}]}
            self.wfile.write(json.dumps(reply).encode())

    def log_message(self, *args):
        pass


@pytest.fixture
def local():
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield LocalLLM(f'http://127.0.0.1:{server.server_port}', 'rover', 5, Config())
    server.shutdown()
    server.server_close()


def test_reply_and_stream(local):
    provider = FallbackProvider(local)
    assert provider.reply([('user', 'hi')]) == 'Hello.'
    spoken = []
    provider.cloud_reply([('user', 'hi')], spoken.append)
    assert ' '.join(spoken) == 'Hello. Good to see you.'
    assert provider.last_backend == 'local'


def test_only_this_machine_is_allowed():
    with pytest.raises(ValueError):
        LocalLLM('http://example.com:8080', 'rover', 5, Config())


def test_prompt_is_stable_across_time_and_keeps_facts():
    first = local_system_prompt(system_prompt('ROVER', 'friendly', 'now', []))
    assert first == local_system_prompt(system_prompt('ROVER', 'friendly', 'later', []))
    assert first == local_system_prompt()
    assert 'tea' in local_system_prompt(
        system_prompt('ROVER', 'friendly', 'now', [('likes', 'tea')])
    )
