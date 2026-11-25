"""Opt-in real backend checks. Cloud requests require --cloud."""

import argparse
import statistics
import time
from pathlib import Path

from rover import Brain, Memory
from rover.audio.stt import VoskSTT, WhisperSTT
from rover.audio.tts import EspeakTTS, PiperTTS
from rover.audio.vad import SileroVAD
from rover.audio.wake import OpenWake
from rover.config import Config
from rover.providers import configured_provider
from tools.metrics import elapsed_ms, host, read_pcm, report_json


def _parse(parser: argparse.ArgumentParser, argv=None) -> argparse.Namespace:
    for option in (
        'vosk-model',
        'whisper-model',
        'piper-model',
        'speech-wav',
        'wake-model',
        'wake-wav',
        'negative-wav',
    ):
        parser.add_argument(f'--{option}')
    parser.add_argument('--espeak', default='espeak')
    parser.add_argument('--silero', action='store_true')
    parser.add_argument('--cloud', action='store_true', dest='online')
    args = parser.parse_args(argv)
    if (args.vosk_model or args.whisper_model) and not args.speech_wav:
        parser.error('STT verification requires --speech-wav.')
    if args.wake_model and not args.wake_wav:
        parser.error('Wake verification requires --wake-wav.')
    return args


def offline_median(config: Config) -> float:
    memory = Memory(':memory:')
    try:
        brain = Brain(memory, config=config)
        timings = []
        for _ in range(100):
            start = time.perf_counter()
            brain.respond('time')
            timings.append(elapsed_ms(start))
        return round(statistics.median(timings), 4)
    finally:
        memory.close()


def _wake(args: argparse.Namespace) -> dict[str, int]:
    detector = OpenWake(args.wake_model)

    def detect(path: str) -> int:
        detector.reset()
        data = read_pcm(path)
        return sum(detector(data[i : i + 2560]) for i in range(0, len(data) - 2559, 2560))

    result = {'positive_hits': detect(args.wake_wav)}
    if args.negative_wav:
        result['negative_hits'] = detect(args.negative_wav)
    return result


def _silero() -> dict[str, int]:
    vad = SileroVAD()
    return {'speech_frames': sum(vad(bytes(2560)) for _ in range(10))}


def model_paths(backend, model):
    """Files required by a standard model profile."""
    path = Path(model)
    if backend == 'whisper':
        return [path / name for name in ('config.json', 'tokenizer.json', 'model.bin')]
    if backend == 'vosk':
        return [path / 'am' / 'final.mdl', path / 'conf' / 'model.conf']
    return [path, path.with_suffix(path.suffix + '.json')]


def check_model_files(backend, model):
    return all(path.is_file() for path in model_paths(backend, model))


def _checks(args, provider):
    phrase = 'Hello from Rover'
    prompt = [('user', 'Say hello in five words.')]
    yield 'espeak', lambda: {'wav_bytes': len(EspeakTTS(args.espeak).synthesize(phrase))}
    if args.piper_model:
        yield 'piper', lambda: {'wav_bytes': len(PiperTTS(args.piper_model).synthesize(phrase))}
    if args.silero:
        yield 'silero_silence', _silero
    if args.whisper_model:
        yield (
            'whisper',
            lambda: WhisperSTT(args.whisper_model).transcribe(read_pcm(args.speech_wav)),
        )
    if args.vosk_model:
        yield 'vosk', lambda: VoskSTT(args.vosk_model).transcribe(read_pcm(args.speech_wav))
    if args.wake_model:
        yield 'wake_word', lambda: _wake(args)
    if provider and provider.cloud:
        yield 'cloud_llm', lambda: provider.cloud.reply(prompt)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    args = _parse(parser, argv)
    try:
        config = Config.from_env()
    except ValueError as exc:
        parser.error(str(exc))
    provider = configured_provider(parser, args, config)
    checks = {'offline_time_command': {'median_ms': offline_median(config)}}
    failed = False
    for name, check in _checks(args, provider):
        start = time.perf_counter()
        try:
            if name in ('whisper', 'vosk', 'piper') and not check_model_files(
                name, getattr(args, f'{name}_model')
            ):
                raise ValueError('Model files are missing.')
            checks[name] = {'result': check(), 'seconds': round(elapsed_ms(start) / 1000, 4)}
        except Exception as exc:
            failed = True
            checks[name] = {'error_type': type(exc).__name__}
    report_json({**host(), 'checks': checks})
    return int(failed)
