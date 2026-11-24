"""Run ROVER voice mode with local audio engines."""

import argparse
import sqlite3
import subprocess
import sys

from rover import Brain, Memory, configured_provider
from rover.audio.capture import run_microphone
from rover.audio.pipeline import VoicePipeline
from rover.audio.stt import VoskSTT, WhisperSTT
from rover.audio.tts import EspeakTTS, PiperTTS
from rover.audio.vad import SileroVAD
from rover.audio.wake import OpenWake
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
    parser.add_argument('--whisper-threads', type=int, default=2)
    parser.add_argument('--wake-model', default='hey_jarvis')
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
        print('Listening for configured wake word. Ctrl+C to exit.', flush=True)
        run_microphone(pipeline)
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


def _pipeline(args: argparse.Namespace, memory: Memory, provider, config: Config) -> VoicePipeline:
    stt = (
        VoskSTT(args.vosk_model)
        if args.vosk_model
        else WhisperSTT(args.whisper_model, args.whisper_threads)
    )
    tts = (
        PiperTTS(args.piper_model)
        if args.piper_model
        else EspeakTTS(args.espeak, args.espeak_voice, args.espeak_rate)
    )
    vad = SileroVAD() if args.silero else None
    return VoicePipeline(
        Brain(memory, provider, config=config),
        stt,
        tts,
        OpenWake(args.wake_model),
        vad=vad,
        followup_seconds=config.followup_seconds,
    )
