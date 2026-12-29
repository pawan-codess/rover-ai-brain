import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest


def test_demo_http():
    root = Path(__file__).resolve().parents[1]
    process = subprocess.Popen(
        [sys.executable, '-u', '-c', 'from demo import serve; serve(0)'],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    try:
        line = process.stdout.readline()
        base = re.search(r'http://127\.0\.0\.1:\d+', line).group()
        with urllib.request.urlopen(base, timeout=5) as response:
            page = response.read().decode()
        token = re.search(r"'X-Rover-Token':'([0-9a-f]{64})'", page).group(1)

        def send(text, auth=token):
            request = urllib.request.Request(
                base + '/chat',
                json.dumps({'text': text}).encode(),
                {'Content-Type': 'application/json', 'X-Rover-Token': auth},
            )
            with urllib.request.urlopen(request, timeout=5) as response:
                return json.load(response)['reply']

        assert send('Remember my name is Alex') == "Got it. I'll remember that."
        assert send('What is my name?') == 'Alex'
        assert 'not connected' in send('Look left')
        assert 'remind you to study in 1 minute' in send('Remind me in 1 minute to study')
        assert 'study' in send('List reminders')
        with pytest.raises(urllib.error.HTTPError) as err:
            send('hello', 'bad')
        assert err.value.code == 403
    finally:
        process.terminate()
        process.wait(timeout=5)
