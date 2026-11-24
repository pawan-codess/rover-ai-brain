"""Run ROVER voice mode with local audio engines."""
import argparse
from config import Config
import os
from audio_backends import VoskSTT, EspeakTTS, OpenWake, run_microphone
from rover import Brain, Memory, Gemini
from voice import VoicePipeline, energy_vad
from neural_audio import PiperTTS, SileroVAD
from runtime import LocalLLM


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--vosk-model', required=True)
    parser.add_argument('--wake-model', default='hey_jarvis')
    parser.add_argument('--espeak', default='espeak')
    parser.add_argument('--piper-model')
    parser.add_argument('--silero', action='store_true')
    try:
        config = Config.from_env()
    except ValueError as exc:
        parser.error(str(exc))
    parser.add_argument('--db', default=config.db_path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--online', action='store_true')
    mode.add_argument('--local', action='store_true')
    parser.add_argument('--local-port', type=int, default=config.local_port)
    args = parser.parse_args()
    provider = Gemini(os.environ['GEMINI_API_KEY'], os.environ['ROVER_MODEL']) if args.online else LocalLLM(args.local_port) if args.local else None
    memory = Memory(args.db)
    try:
        pipeline = VoicePipeline(Brain(memory, provider, config=config), VoskSTT(args.vosk_model), PiperTTS(args.piper_model) if args.piper_model else EspeakTTS(args.espeak), OpenWake(args.wake_model), vad=SileroVAD() if args.silero else energy_vad)
        print('Listening for configured wake word. Ctrl+C to exit.', flush=True)
        run_microphone(pipeline)
    except KeyboardInterrupt:
        pass
    finally:
        memory.close()


if __name__ == '__main__':
    main()
