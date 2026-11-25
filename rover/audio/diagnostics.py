"""Console-only diagnostics for the existing voice state machine."""

import json
import os


class VoiceDiagnostics:
    def __init__(self, verbose: bool = False):
        self.verbose = verbose

    def __call__(self, event: str, message: str, **details) -> None:
        if event == 'frame timing':
            return
        for variable in ('GEMINI_API_KEY', 'GROQ_API_KEY'):
            key = os.getenv(variable)
            if key:
                message = message.replace(key, '[redacted]')
        text = ''.join(char if char.isprintable() else ' ' for char in message)
        suffix = f' {json.dumps(details)}' if self.verbose and details else ''
        print(f'[{event.upper()}] {text}{suffix}', flush=True)
