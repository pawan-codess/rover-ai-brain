"""Run ROVER voice mode with local audio engines."""
import argparse
import sqlite3
import subprocess
import sys
from config import Config
from audio_backends import VoskSTT, WhisperSTT, EspeakTTS, OpenWake, run_microphone
from rover import Brain, Memory, configured_provider
from voice import VoicePipeline
from neural_audio import PiperTTS, SileroVAD


def main():
    parser = argparse.ArgumentParser()
    stt_options = parser.add_mutually_exclusive_group(required=True)
    stt_options.add_argument('--vosk-model')
    stt_options.add_argument('--whisper-model')
    parser.add_argument('--whisper-threads', type=int, default=2)
    parser.add_argument('--wake-model', default='hey_jarvis')
    parser.add_argument('--espeak', default='espeak')
    parser.add_argument('--espeak-voice', default='en')
    parser.add_argument('--espeak-rate', type=int, default=175)
    parser.add_argument('--piper-model')
    parser.add_argument('--silero', action='store_true')
    try:
        config = Config.from_env()
    except ValueError as exc:
        parser.error(str(exc))
    parser.add_argument('--db', default=config.db_path)
    parser.add_argument('--online', action='store_true')
    parser.add_argument('--local', action='store_true')
    parser.add_argument('--local-port', type=int, default=config.local_port)
    args = parser.parse_args()
    provider = configured_provider(parser, args, config)
    memory = None
    try:
        memory = Memory(args.db)
        stt = VoskSTT(args.vosk_model) if args.vosk_model else WhisperSTT(args.whisper_model, args.whisper_threads)
        tts = PiperTTS(args.piper_model) if args.piper_model else EspeakTTS(args.espeak, args.espeak_voice, args.espeak_rate)
        vad = SileroVAD() if args.silero else None
        pipeline = VoicePipeline(Brain(memory, provider, config=config), stt, tts, OpenWake(args.wake_model),
                                 vad=vad, followup_seconds=config.followup_seconds)
        print('Listening for configured wake word. Ctrl+C to exit.', flush=True)
        run_microphone(pipeline)
    except KeyboardInterrupt:
        pass
    except ImportError as exc:
        print(f'Voice dependency unavailable. Install the matching audio profile. ({exc})', file=sys.stderr)
        return 1
    except (OSError, RuntimeError, ValueError, sqlite3.Error, subprocess.SubprocessError) as exc:
        print(f'Voice mode stopped: {exc}. Check audio devices, model paths, and voice options.', file=sys.stderr)
        return 1
    finally:
        if memory is not None:
            memory.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
