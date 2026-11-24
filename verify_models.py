"""Opt-in real backend checks. No paid requests unless --cloud is passed."""
import argparse
import json
import os
import platform
import statistics
import time
import wave
from audio_backends import EspeakTTS, VoskSTT, WhisperSTT, OpenWake
from rover import Brain, Memory, Gemini
from runtime import LocalLLM


def pcm(path):
    with wave.open(path, 'rb') as source:
        if (source.getframerate(), source.getnchannels(), source.getsampwidth()) != (16000, 1, 2):
            raise ValueError('Use 16 kHz mono PCM16 WAV')
        return source.readframes(source.getnframes())


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--vosk-model')
    p.add_argument('--whisper-model')
    p.add_argument('--piper-model')
    p.add_argument('--espeak', default='espeak')
    p.add_argument('--silero', action='store_true')
    p.add_argument('--speech-wav')
    p.add_argument('--wake-model')
    p.add_argument('--wake-wav')
    p.add_argument('--negative-wav')
    p.add_argument('--local-port', type=int)
    p.add_argument('--cloud', action='store_true')
    args = p.parse_args()
    if (args.vosk_model or args.whisper_model) and not args.speech_wav:
        p.error('STT verification requires --speech-wav.')
    if args.wake_model and not args.wake_wav:
        p.error('Wake verification requires --wake-wav.')
    report = {'platform': platform.platform(), 'python': platform.python_version(), 'checks': {}}
    failed = False
    def check(name, fn):
        nonlocal failed
        start = time.perf_counter()
        try:
            report['checks'][name] = {'result': fn(), 'seconds': round(time.perf_counter()-start, 4)}
        except Exception as exc:
            failed = True
            report['checks'][name] = {'error_type': type(exc).__name__}
    memory = Memory(':memory:')
    try:
        brain = Brain(memory)
        timings = []
        for _ in range(100):
            start = time.perf_counter()
            brain.respond('time')
            timings.append((time.perf_counter()-start)*1000)
        report['checks']['offline_time_command'] = {'median_ms': round(statistics.median(timings), 4)}
        check('espeak', lambda: {'wav_bytes': len(EspeakTTS(args.espeak).synthesize('Hello from Rover'))})
        if args.piper_model:
            from neural_audio import PiperTTS
            check('piper', lambda: {'wav_bytes': len(PiperTTS(args.piper_model).synthesize('Hello from Rover'))})
        if args.silero:
            from neural_audio import SileroVAD
            def check_silero():
                vad = SileroVAD()
                return {'speech_frames': sum(vad(bytes(2560)) for _ in range(10))}
            check('silero_silence', check_silero)
        if args.whisper_model and args.speech_wav:
            check('whisper', lambda: WhisperSTT(args.whisper_model).transcribe(pcm(args.speech_wav)))
        if args.vosk_model and args.speech_wav:
            check('vosk', lambda: VoskSTT(args.vosk_model).transcribe(pcm(args.speech_wav)))
        if args.wake_model and args.wake_wav:
            def wake_check():
                detector = OpenWake(args.wake_model)
                def detect(path):
                    detector.reset()
                    data = pcm(path)
                    hits = 0
                    for i in range(0, len(data)-2559, 2560):
                        hits += bool(detector(data[i:i+2560]))
                    return hits
                result = {'positive_hits': detect(args.wake_wav)}
                if args.negative_wav:
                    result['negative_hits'] = detect(args.negative_wav)
                return result
            check('wake_word', wake_check)
        if args.local_port:
            check('local_llm', lambda: LocalLLM(args.local_port).reply([('user','Say hello in five words.')]))
        if args.cloud:
            check('cloud_llm', lambda: Gemini(os.environ['GEMINI_API_KEY'], os.environ['ROVER_MODEL']).reply([('user','Say hello in five words.')]))
    finally:
        memory.close()
    print(json.dumps(report, indent=2))
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
