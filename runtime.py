"""Local inference adapter and reminder delivery helpers."""
import json
import queue
import threading
import urllib.request
import time
from config import Config
from providers import read_json, system_prompt


class LocalLLM:
    def __init__(self, port=8080, timeout=8):
        if not 1 <= port <= 65535:
            raise ValueError('Invalid port')
        self.url = f'http://127.0.0.1:{port}/v1/chat/completions'
        self.prompt = None
        self.timeout = timeout

    def _open(self, history, stream=False):
        prompt = self.prompt or system_prompt('ROVER', 'friendly', Config().format_time(time.time()), [])
        messages = [{'role': 'system', 'content': prompt}]
        messages.extend({'role': 'assistant' if role == 'model' else 'user', 'content': text} for role, text in history)
        body = {'messages': messages, 'max_tokens': 128, 'temperature': 0.5, 'stream': stream}
        req = urllib.request.Request(self.url, json.dumps(body).encode(), {'Content-Type': 'application/json'})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return opener.open(req, timeout=self.timeout)

    def reply(self, history):
        with self._open(history) as response:
            data = read_json(response)
        answer = data['choices'][0]['message']['content']
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError('Empty local model response')
        return answer.strip()

    def reply_stream(self, history):
        """Yield bounded text deltas from llama.cpp SSE events."""
        with self._open(history, stream=True) as response:
            received = 0
            for _ in range(4096):
                line = response.readline(65537)
                if not line:
                    raise ValueError('Model stream ended before its completion marker.')
                if len(line) > 65536:
                    raise ValueError('Oversized model stream event.')
                if not line.startswith(b'data:'):
                    continue
                data = line[5:].strip()
                if data == b'[DONE]':
                    if not received:
                        raise ValueError('Empty model stream.')
                    return
                event = json.loads(data)
                choices = event['choices']
                if not choices:
                    continue
                delta = choices[0]['delta'].get('content')
                if delta is None:
                    continue
                if not isinstance(delta, str):
                    raise ValueError('Invalid model stream delta.')
                remaining = 2000 - received
                if delta:
                    yield delta[:remaining]
                    received += len(delta)
                if received >= 2000:
                    return
            raise ValueError('Too many model stream events.')


def deliver_due(companion, notify):
    """Acknowledge only after delivery; failed notifications remain pending."""
    for reminder_id, label in companion.due():
        notify(label)
        companion.acknowledge(reminder_id)


TEXT_HELP = """Talk to the companion or try:
  time, hello, tell me a joke
  My favorite food is momo. | What is my favorite food? | Forget my favorite food.
  Remind me to study. | Make it 10 minutes. | Every day at 8 am remind me to stretch.
  List reminders | Cancel reminder 1
  Call yourself Milo | Personality playful | Style Use short rhymes | Style reset
  Show history | Clear history | Forget our conversation
  Look left | Look right | Look center | Stop moving (requires an independent controller)
  Quit or exit
Time, memory, reminders, and small talk work offline."""


def text_loop(brain, read=input, write=print):
    """Only the SQLite-owning thread responds and delivers reminders."""
    messages = queue.Queue(maxsize=1)
    permits = queue.Queue(maxsize=1)
    stopped = threading.Event()

    def reader():
        while not stopped.is_set():
            permits.get()
            if stopped.is_set():
                return
            try:
                text = read('You: ')
            except (EOFError, KeyboardInterrupt, StopIteration):
                messages.put(None)
                return
            messages.put(text)

    threading.Thread(target=reader, daemon=True).start()
    try:
        while True:
            deliver_due(brain.companion, lambda label: write('ROVER reminder: ' + label))
            permits.put_nowait(True)
            while True:
                try:
                    text = messages.get(timeout=0.25)
                    break
                except queue.Empty:
                    deliver_due(brain.companion, lambda label: write('\nROVER reminder: ' + label))
            if text is None or text.strip().lower() in ('exit', 'quit'):
                return
            write('ROVER: ' + brain.respond(text))
    except KeyboardInterrupt:
        return
    finally:
        stopped.set()
        try:
            permits.put_nowait(False)
        except queue.Full:
            pass
