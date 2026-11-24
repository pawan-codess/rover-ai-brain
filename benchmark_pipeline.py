"""Measure WAV-to-synthesized-speech processing without opening audio devices."""
import argparse
import json
import platform
import sqlite3
import subprocess
import time
import tracemalloc
import wave
from pathlib import Path

from audio_backends import EspeakTTS, VoskSTT, WhisperSTT
from config import Config
from neural_audio import PiperTTS
from rover import Brain, Memory, configured_provider
from voice import AdaptiveEnergyVAD


def load_audio(path):
    with wave.open(str(path), 'rb') as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (16000, 1, 2):
            raise ValueError('Use a 16 kHz mono PCM16 WAV.')
        if not 0 < wav.getnframes() <= 30 * 16000:
            raise ValueError('Provide between 1 sample and 30 seconds of audio.')
        data = wav.readframes(wav.getnframes())
        if len(data) != 2 * wav.getnframes():
            raise ValueError('Truncated WAV.')
        return data


def rss_bytes():
    try:
        import resource
    except ImportError:
        return None
    size = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return size if platform.system() == 'Darwin' else size * 1024


def benchmark(path, stt_factory, tts_factory, provider=None, runs=2, *, models=None, fixture=False):
    samples = load_audio(path)
    results = {
        'os': platform.platform(), 'architecture': platform.machine(), 'python': platform.python_version(),
        'audio_seconds': len(samples) / 32000, 'models': models or {},
        'evidence': 'simulated' if fixture else 'real', 'runs': [], 'unavailable': {},
    }
    tracemalloc.start()
    memory = None
    try:
        start = time.perf_counter()
        stt, tts = stt_factory(), tts_factory()
        memory = Memory(':memory:')
        brain = Brain(memory, provider)
        results['cold_initialization_ms'] = (time.perf_counter() - start) * 1000
        for _ in range(runs):
            brain.history.clear()
            timings = {}
            start = time.perf_counter()
            stage = start
            vad = AdaptiveEnergyVAD()
            frames = [samples[i:i + 2560] for i in range(0, len(samples), 2560)]
            for frame in frames[:6]:
                vad.observe_ambient(frame)
            candidates = [i for i, frame in enumerate(frames) if vad(frame)]
            timings['vad_ms'] = (time.perf_counter() - stage) * 1000
            if not candidates:
                timings['skipped'] = 'VAD detected no speech; STT, reply and TTS skipped.'
                results['runs'].append(timings)
                continue
            stage = time.perf_counter()
            speech = b''.join(frames[max(0, candidates[0] - 1):candidates[-1] + 2])
            text = stt.transcribe(speech).strip()
            timings['stt_ms'] = (time.perf_counter() - stage) * 1000
            if not text:
                timings['skipped'] = 'STT returned no text; reply and TTS skipped.'
                results['runs'].append(timings)
                continue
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
            results['runs'].append(timings)
        results['peak_python_allocations_bytes'] = tracemalloc.get_traced_memory()[1]
        results['process_peak_rss_bytes'] = rss_bytes()
        if results['process_peak_rss_bytes'] is None:
            results['unavailable']['process_peak_rss_bytes'] = 'No getrusage on this platform.'
    finally:
        if memory is not None:
            memory.close()
        tracemalloc.stop()
    results['unavailable']['first_spoken_sentence_ms'] = 'This benchmark synthesizes a WAV without playback.'
    results['unavailable']['external_server_rss_bytes'] = 'Measure an external inference server separately.'
    return results


class FixtureSTT:
    def __init__(self, transcript):
        self.transcript = transcript

    def transcribe(self, pcm):
        return self.transcript


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', type=Path)
    stt = parser.add_mutually_exclusive_group(required=True)
    stt.add_argument('--vosk-model', type=Path)
    stt.add_argument('--whisper-model', type=Path)
    stt.add_argument('--fixture-transcript', help='Mark STT as simulated and use this known transcript.')
    parser.add_argument('--whisper-threads', type=int, default=2)
    parser.add_argument('--piper-model', type=Path)
    parser.add_argument('--espeak', default='espeak')
    parser.add_argument('--online', action='store_true')
    parser.add_argument('--local', action='store_true')
    parser.add_argument('--local-port', type=int, default=None)
    parser.add_argument('--runs', type=int, choices=range(1, 11), default=2)
    args = parser.parse_args()
    try:
        config = Config.from_env()
    except ValueError as exc:
        parser.error(str(exc))
    if args.local_port is None:
        args.local_port = config.local_port
    provider = configured_provider(parser, args, config)
    models = {'vad': 'adaptive_rms', 'reply': [
        name for enabled, name in ((args.online, 'gemini'), (args.local, 'llama.cpp'), (True, 'offline rules')) if enabled
    ]}
    if args.vosk_model:
        stt_factory = lambda: VoskSTT(args.vosk_model)
        models['stt'] = 'vosk/' + args.vosk_model.name
    elif args.whisper_model:
        stt_factory = lambda: WhisperSTT(args.whisper_model, args.whisper_threads)
        models['stt'] = 'faster-whisper/' + args.whisper_model.name
    else:
        stt_factory = lambda: FixtureSTT(args.fixture_transcript)
        models['stt'] = 'simulated transcript'
    tts_factory = (lambda: PiperTTS(str(args.piper_model))) if args.piper_model else lambda: EspeakTTS(args.espeak)
    models['tts'] = 'piper/' + args.piper_model.name if args.piper_model else 'espeak'
    try:
        report = benchmark(args.wav, stt_factory, tts_factory, provider, args.runs,
                           models=models, fixture=args.fixture_transcript is not None)
    except (OSError, ImportError, ValueError, RuntimeError, EOFError, wave.Error, sqlite3.Error, subprocess.SubprocessError) as exc:
        print(json.dumps({'error': str(exc), 'models': models}))
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
