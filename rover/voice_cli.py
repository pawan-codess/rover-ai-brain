"""Run ROVER voice mode with local audio engines."""

import argparse
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from rover import Brain, Memory, configured_provider
from rover.audio.capture import run_microphone
from rover.audio.diagnostics import VoiceDiagnostics
from rover.audio.model_cache import CachedSTT, CachedTTS
from rover.audio.pipeline import VoicePipeline
from rover.audio.stt import VoskSTT, WhisperSTT, load_vocabulary
from rover.audio.tts import EspeakTTS, PiperTTS
from rover.audio.vad import AdaptiveEnergyVAD, SileroVAD
from rover.audio.wake import OpenWake, default_wake_model, wake_phrase
from rover.config import Config
from rover.providers import add_provider_options


def _device(value: str) -> str | int:
    return int(value) if value.isdecimal() else value


def _select_devices(args: argparse.Namespace) -> bool:
    import sounddevice as sd

    if args.list_devices:
        print(sd.query_devices())
        return True
    for value, kind in ((args.input_device, 'input'), (args.output_device, 'output')):
        if value is not None:
            try:
                sd.query_devices(value, kind=kind)
            except (ValueError, sd.PortAudioError) as exc:
                raise ValueError(f'Invalid {kind} device. Run --list-devices. ({exc})') from exc
    sd.default.device = (args.input_device, args.output_device)
    return False


def _parser(config: Config) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    stt_options = parser.add_mutually_exclusive_group(required=True)
    stt_options.add_argument('--vosk-model')
    stt_options.add_argument('--whisper-model')
    stt_options.add_argument('--list-devices', action='store_true')
    parser.add_argument('--input-device', type=_device)
    parser.add_argument('--output-device', type=_device)
    parser.add_argument('--vocabulary-file', type=Path)
    parser.add_argument('--model-idle-seconds', type=float, default=120)
    parser.add_argument('--whisper-threads', type=int, default=2)
    parser.add_argument('--wake-model', default=default_wake_model())
    parser.add_argument('--wake-consecutive', type=int, choices=range(1, 6), default=1)
    parser.add_argument('--wake-threshold', type=float, default=0.5)
    parser.add_argument('--endpoint-ms', type=int, choices=range(320, 1601, 80), default=800)
    parser.add_argument('--speech-start-seconds', type=float, default=3)
    parser.add_argument('--min-speech-ms', type=int, choices=range(80, 481, 80), default=80)
    parser.add_argument('--vad-threshold', type=int, default=500)
    parser.add_argument('--followup-seconds', type=float, default=config.followup_seconds)
    parser.add_argument('--verbose', action='store_true')
    parser.add_argument('--wake-beep', action='store_true')
    parser.add_argument('--espeak', default='espeak')
    parser.add_argument('--espeak-voice', default='en')
    parser.add_argument('--espeak-rate', type=int, default=175)
    parser.add_argument('--piper-model')
    parser.add_argument('--silero', action='store_true')
    parser.add_argument('--db', default=config.db_path)
    add_provider_options(parser, config.local_port)
    return parser


def main() -> int:
    try:
        config = Config.from_env()
    except ValueError as exc:
        argparse.ArgumentParser().error(str(exc))
    parser = _parser(config)
    args = parser.parse_args()
    memory = None
    try:
        if args.list_devices or args.input_device is not None or args.output_device is not None:
            if _select_devices(args):
                return 0
        provider = configured_provider(parser, args, config)
        memory = Memory(args.db)
        pipeline = _pipeline(args, memory, provider, config)
        pipeline.emit('ready', 'Wake detector ready. Ctrl+C to exit.')
        run_microphone(pipeline, wake_beep=args.wake_beep)
    except KeyboardInterrupt:
        pass
    except ImportError as exc:
        print(
            f'Voice dependency unavailable. Install the matching audio profile. ({exc})',
            file=sys.stderr,
        )
        return 1
    except (OSError, RuntimeError, ValueError, sqlite3.Error, subprocess.SubprocessError) as exc:
        print(
            f'Voice mode stopped: {exc}. Check audio devices, model paths, and voice options.',
            file=sys.stderr,
        )
        return 1
    finally:
        if memory is not None:
            memory.close()
    return 0


def _pipeline(args, memory, provider, config, *, diagnostics=None, playback=None):
    if not 0.08 <= args.speech_start_seconds <= 10:
        raise ValueError('Speech start timeout must be between 0.08 and 10 seconds.')
    if not 0 < args.model_idle_seconds < float('inf'):
        raise ValueError('Model idle time must be positive and finite.')
    if diagnostics is None:
        diagnostics = VoiceDiagnostics(args.verbose)
    recognizer = Path(args.vosk_model or args.whisper_model).name
    voice = Path(args.piper_model).stem if args.piper_model else 'eSpeak'
    sources = _provider_names(provider)
    wake_name = wake_phrase(args.wake_model)
    diagnostics('rover', 'AI Companion')
    diagnostics('setup', f'Wake: {wake_name} | STT: {recognizer} | Voice: {voice}')
    diagnostics('setup', f'Reply chain: {sources}')
    hints = {'vocabulary': load_vocabulary(args.vocabulary_file)} if args.vocabulary_file else {}

    def build_stt():
        if args.vosk_model:
            return VoskSTT(args.vosk_model)
        return WhisperSTT(args.whisper_model, args.whisper_threads, **hints)

    stt = CachedSTT(build_stt, args.model_idle_seconds)
    tts = (
        CachedTTS(lambda: PiperTTS(args.piper_model), args.model_idle_seconds)
        if args.piper_model
        else EspeakTTS(args.espeak, args.espeak_voice, args.espeak_rate)
    )

    def expire_models():
        now = time.monotonic()
        expired = stt.expire(now)
        if isinstance(tts, CachedTTS):
            expired = tts.expire(now) or expired
        if (
            expired
            and stt.engine is None
            and (not isinstance(tts, CachedTTS) or tts.engine is None)
        ):
            diagnostics('models idle', 'Released inactive voice models.')

    vad = SileroVAD() if args.silero else AdaptiveEnergyVAD(args.vad_threshold)
    diagnostics('loading', 'Wake model')
    brain = Brain(memory, provider, config=config)
    brain.diagnostics = diagnostics
    if provider is not None:
        provider.diagnostics = diagnostics
    return VoicePipeline(
        brain,
        stt,
        tts,
        OpenWake(args.wake_model, args.wake_threshold, args.wake_consecutive),
        vad=vad,
        followup_seconds=args.followup_seconds,
        silence_frames=args.endpoint_ms // 80,
        onset_frames=round(args.speech_start_seconds / 0.08),
        diagnostics=diagnostics,
        recover=True,
        expire_models=expire_models,
        playback=playback,
        min_voiced_frames=args.min_speech_ms // 80,
    )


def _provider_names(provider) -> str:
    names = []
    if provider and provider.cloud:
        names.append(provider._cloud_name())
        if provider.secondary:
            names.append(provider.secondary._cloud_name())
    if provider and provider.local:
        names.append('llama.cpp')
    return ' → '.join([*names, 'offline rules'])
