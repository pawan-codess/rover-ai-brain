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


def test_prompt_keeps_persona_first_and_user_data_last():
    def prompt(when, facts):
        return local_system_prompt(system_prompt('ROVER', 'friendly', when, facts))

    morning = prompt('2026-12-29 08:05:00 +0545', [])
    evening = prompt('2026-12-29 19:30:00 +0545', [('name', 'Pawan'), ('likes', 'tea')])
    assert morning.split('Data (')[0] == evening.split('Data (')[0]
    assert 'Now: Tuesday, 8:05 am' in morning and "User's name: unknown" in morning
    assert "User's name: Pawan" in evening and 'Saved facts: likes: tea' in evening
    assert 'Kathmandu Engineering College' in local_system_prompt()


def test_brain_sends_name_and_reminders():
    from rover import Brain, Memory
    from rover.reminders import describe_reminder

    memory = Memory(':memory:')
    brain = Brain(memory, FallbackProvider(None), config=Config(), clock=lambda: 1_798_520_000)
    brain.memory.remember('name', 'Pawan', 'default')
    brain.respond('remind me to take medicine at 9 pm')
    facts = dict(brain._context_facts([]))
    assert facts['name'] == 'Pawan'
    assert facts['reminder'].startswith('take medicine at 9:00 pm')
    now = Config().local_time(1_798_520_000)
    assert 'was due' in describe_reminder('call dad', now, now)
