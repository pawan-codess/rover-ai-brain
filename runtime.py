"""Local inference adapter and reminder delivery helpers."""
import json
import queue
import threading
import urllib.request
import time
from config import Config
from providers import read_json, system_prompt


class LocalLLM:
    def __init__(self, port=8080):
        if not 1 <= port <= 65535:
            raise ValueError('Invalid port')
        self.url = f'http://127.0.0.1:{port}/v1/chat/completions'
        self.prompt = None

    def reply(self, history):
        prompt = self.prompt or system_prompt('ROVER', 'friendly', Config().format_time(time.time()), [])
        messages = [{'role': 'system', 'content': prompt}]
        messages.extend({'role': 'assistant' if role == 'model' else 'user', 'content': text} for role, text in history)
        body = {'messages': messages, 'max_tokens': 128, 'temperature': 0.5, 'stream': False}
        req = urllib.request.Request(self.url, json.dumps(body).encode(), {'Content-Type': 'application/json'})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=8) as response:
            data = read_json(response)
        answer = data['choices'][0]['message']['content']
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError('Empty local model response')
        return answer.strip()


def deliver_due(companion, notify):
    """Acknowledge only after delivery; failed notifications remain pending."""
    for reminder_id, label in companion.due():
        notify(label)
        companion.acknowledge(reminder_id)


def text_loop(brain, read=input, write=print):
    """Poll reminders on the SQLite-owning thread while input blocks separately."""
    messages = queue.Queue(maxsize=1)

    def reader():
        while True:
            try:
                value = read('You: ')
            except (EOFError, KeyboardInterrupt):
                value = None
            messages.put(value)
            if value is None or value.strip().lower() in ('exit', 'quit'):
                return

    threading.Thread(target=reader, daemon=True).start()
    while True:
        deliver_due(brain.companion, lambda label: write('ROVER reminder: ' + label))
        try:
            text = messages.get(timeout=0.25)
        except queue.Empty:
            continue
        if text is None or text.strip().lower() in ('exit', 'quit'):
            return
        write('ROVER: ' + brain.respond(text))
