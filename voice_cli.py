"""Run ROVER voice mode with local audio engines."""
import argparse
import os
from audio_backends import VoskSTT, EspeakTTS, OpenWake, run_microphone
from rover import Brain, Memory, Gemini
from voice import VoicePipeline


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--vosk-model', required=True)
    parser.add_argument('--wake-model', default='hey_jarvis')
    parser.add_argument('--espeak', default='espeak')
    parser.add_argument('--db', default='rover.db')
    parser.add_argument('--online', action='store_true')
    args = parser.parse_args()
    provider = Gemini(os.environ['GEMINI_API_KEY'], os.environ['ROVER_MODEL']) if args.online else None
    memory = Memory(args.db)
    try:
        pipeline = VoicePipeline(Brain(memory, provider), VoskSTT(args.vosk_model), EspeakTTS(args.espeak), OpenWake(args.wake_model))
        print('Listening for configured wake word. Ctrl+C to exit.', flush=True)
        run_microphone(pipeline)
    except KeyboardInterrupt:
        pass
    finally:
        memory.close()


if __name__ == '__main__':
    main()
