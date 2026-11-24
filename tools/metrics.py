"""Common I/O and measurement helpers for backend checks."""

import json
import platform
import time
import wave
from pathlib import Path


def read_pcm(path: str | Path, *, bounded: bool = False) -> bytes:
    with wave.open(str(path), 'rb') as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (16000, 1, 2):
            raise ValueError('Use 16 kHz mono PCM16 WAV.')
        frames = wav.getnframes()
        if bounded and not 0 < frames <= 30 * 16000:
            raise ValueError('Provide between 1 sample and 30 seconds of audio.')
        data = wav.readframes(frames)
        if bounded and len(data) != 2 * frames:
            raise ValueError('Truncated WAV.')
        return data


def host() -> dict[str, str]:
    return {'platform': platform.platform(), 'python': platform.python_version()}


def elapsed_ms(start: float) -> float:
    return (time.perf_counter() - start) * 1000


def report_json(report: dict) -> None:
    print(json.dumps(report, indent=2))
