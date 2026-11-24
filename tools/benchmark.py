"""Measure WAV-to-synthesized-speech processing without opening audio devices."""

import argparse
import json
import platform
import sqlite3
import subprocess
import time
import tracemalloc
import wave
from functools import partial
from pathlib import Path

from rover import Brain, Memory, configured_provider
from rover.audio.stt import VoskSTT, WhisperSTT
from rover.audio.tts import EspeakTTS, PiperTTS
from rover.audio.vad import AdaptiveEnergyVAD
from rover.config import Config
from rover.providers import add_provider_options
from tools.metrics import elapsed_ms, host, read_pcm, report_json


def rss_bytes():
    try:
        import resource
    except ImportError:
        return None
    size = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return size if platform.system() == 'Darwin' else size * 1024


def benchmark(path, stt_factory, tts_factory, provider=None, runs=2, *, models=None, fixture=False):
    samples = read_pcm(path, bounded=True)
    results = {
        'os': host()['platform'],
        'architecture': platform.machine(),
        'python': host()['python'],
        'audio_seconds': len(samples) / 32000,
        'models': models or {},
        'evidence': 'simulated' if fixture else 'real',
        'runs': [],
        'unavailable': {},
    }
    tracemalloc.start()
    memory = None
    try:
        start = time.perf_counter()
        stt, tts = stt_factory(), tts_factory()
        memory = Memory(':memory:')
        brain = Brain(memory, provider)
        results['cold_initialization_ms'] = elapsed_ms(start)
        for _ in range(runs):
            results['runs'].append(_measure_turn(samples, brain, stt, tts))
        results['peak_python_allocations_bytes'] = tracemalloc.get_traced_memory()[1]
        results['process_peak_rss_bytes'] = rss_bytes()
        if results['process_peak_rss_bytes'] is None:
            results['unavailable']['process_peak_rss_bytes'] = 'No getrusage on this platform.'
    finally:
        if memory is not None:
            memory.close()
        tracemalloc.stop()
    results['unavailable']['first_spoken_sentence_ms'] = (
        'This benchmark synthesizes a WAV without playback.'
    )
    results['unavailable']['external_server_rss_bytes'] = (
        'Measure an external inference server separately.'
    )
    return results


def _measure_turn(samples, brain, stt, tts):
    brain.history.clear()
    timings = {}
    start = time.perf_counter()
    stage = start
    vad = AdaptiveEnergyVAD()
    frames = [samples[i : i + 2560] for i in range(0, len(samples), 2560)]
    for frame in frames[:6]:
        vad.observe_ambient(frame)
    candidates = [i for i, frame in enumerate(frames) if vad(frame)]
    timings['vad_ms'] = (time.perf_counter() - stage) * 1000
    if not candidates:
        timings['skipped'] = 'VAD detected no speech; STT, reply and TTS skipped.'
        return timings
    stage = time.perf_counter()
    speech = b''.join(frames[max(0, candidates[0] - 1) : candidates[-1] + 2])
    text = stt.transcribe(speech).strip()
    timings['stt_ms'] = (time.perf_counter() - stage) * 1000
    if not text:
        timings['skipped'] = 'STT returned no text; reply and TTS skipped.'
        return timings
    stage = time.perf_counter()
    answer = brain.respond(text)
    finished = time.perf_counter()
    timings['response_backend'] = brain.last_response_backend
    timings['response_ms'] = (finished - stage) * 1000
    timings['first_response_ready_ms'] = (finished - start) * 1000
    timings['synthesized_wav_bytes'] = len(tts.synthesize(answer))
    finished_tts = time.perf_counter()
    timings['tts_ms'] = (finished_tts - finished) * 1000
    timings['end_to_end_ms'] = (finished_tts - start) * 1000
    return timings


class FixtureSTT:
    def __init__(self, transcript):
        self.transcript = transcript

    def transcribe(self, pcm):
        return self.transcript


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', type=Path)
    stt = parser.add_mutually_exclusive_group(required=True)
    stt.add_argument('--vosk-model', type=Path)
    stt.add_argument('--whisper-model', type=Path)
    stt.add_argument(
        '--fixture-transcript', help='Mark STT as simulated and use this known transcript.'
    )
    parser.add_argument('--whisper-threads', type=int, default=2)
    parser.add_argument('--piper-model', type=Path)
    parser.add_argument('--espeak', default='espeak')
    add_provider_options(parser, None)
    parser.add_argument('--runs', type=int, choices=range(1, 11), default=2)
    return parser


def main(argv=None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        config = Config.from_env()
    except ValueError as exc:
        parser.error(str(exc))
    if args.local_port is None:
        args.local_port = config.local_port
    provider = configured_provider(parser, args, config)
    stt_factory, tts_factory, models = _backends(args)
    try:
        report = benchmark(
            args.wav,
            stt_factory,
            tts_factory,
            provider,
            args.runs,
            models=models,
            fixture=args.fixture_transcript is not None,
        )
    except (
        OSError,
        ImportError,
        ValueError,
        RuntimeError,
        EOFError,
        wave.Error,
        sqlite3.Error,
        subprocess.SubprocessError,
    ) as exc:
        print(json.dumps({'error': str(exc), 'models': models}))
        return 1
    report_json(report)
    return 0


def _backends(args: argparse.Namespace):
    models = {
        'vad': 'adaptive_rms',
        'reply': [
            name
            for enabled, name in (
                (args.online, 'gemini'),
                (args.local, 'llama.cpp'),
                (True, 'offline rules'),
            )
            if enabled
        ],
    }
    if args.vosk_model:
        stt_factory = partial(VoskSTT, args.vosk_model)
        models['stt'] = 'vosk/' + args.vosk_model.name
    elif args.whisper_model:
        stt_factory = partial(WhisperSTT, args.whisper_model, args.whisper_threads)
        models['stt'] = 'faster-whisper/' + args.whisper_model.name
    else:
        stt_factory = partial(FixtureSTT, args.fixture_transcript)
        models['stt'] = 'simulated transcript'
    tts_factory = (
        partial(PiperTTS, str(args.piper_model))
        if args.piper_model
        else partial(EspeakTTS, args.espeak)
    )
    models['tts'] = 'piper/' + args.piper_model.name if args.piper_model else 'espeak'
    return stt_factory, tts_factory, models
