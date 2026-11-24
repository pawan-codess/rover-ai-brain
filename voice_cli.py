"""Run ROVER voice mode with local audio engines."""
import argparse
from config import Config
from audio_backends import VoskSTT, EspeakTTS, OpenWake, run_microphone
from rover import Brain, Memory, configured_provider
from voice import VoicePipeline, energy_vad
from neural_audio import PiperTTS, SileroVAD


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--vosk-model', required=True)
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
    provider = configured_provider(parser, args)
    memory = Memory(args.db)
    try:
        pipeline = VoicePipeline(Brain(memory, provider, config=config), VoskSTT(args.vosk_model), PiperTTS(args.piper_model) if args.piper_model else EspeakTTS(args.espeak, args.espeak_voice, args.espeak_rate), OpenWake(args.wake_model), vad=SileroVAD() if args.silero else energy_vad, followup_seconds=config.followup_seconds)
        print('Listening for configured wake word. Ctrl+C to exit.', flush=True)
        run_microphone(pipeline)
    except KeyboardInterrupt:
        pass
    finally:
        memory.close()


if __name__ == '__main__':
    main()
