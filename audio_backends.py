"""Optional offline audio engines; imports are lazy for text-only use."""
import json
import re
import subprocess
import time


class VoskSTT:
    def __init__(self, model_path):
        from vosk import Model, KaldiRecognizer
        self.model = Model(model_path)
        self.recognizer = KaldiRecognizer

    def transcribe(self, pcm):
        recognizer = self.recognizer(self.model, 16000)
        parts = []
        for start in range(0, len(pcm), 8000):
            if recognizer.AcceptWaveform(pcm[start:start + 8000]):
                parts.append(json.loads(recognizer.Result()).get('text', ''))
        parts.append(json.loads(recognizer.FinalResult()).get('text', ''))
        return ' '.join(filter(None, parts))


class EspeakTTS:
    def __init__(self, executable='espeak', voice='en', rate=175):
        if not re.fullmatch(r'[A-Za-z0-9_+.-]{1,40}', voice) or voice in ('.', '..'):
            raise ValueError('Invalid eSpeak voice name.')
        if not 80 <= rate <= 300:
            raise ValueError('eSpeak speech rate must be between 80 and 300.')
        self.executable, self.voice, self.rate = executable, voice, rate

    def synthesize(self, text):
        return subprocess.run([self.executable, '-v', self.voice, '-s', str(self.rate), '--stdout', '--stdin'], input=text[:2000].encode(), stdout=subprocess.PIPE, check=True, timeout=30).stdout

    def speak(self, text):
        import io
        import wave
        import sounddevice as sd
        with wave.open(io.BytesIO(self.synthesize(text))) as audio:
            with sd.RawOutputStream(samplerate=audio.getframerate(), channels=audio.getnchannels(), dtype='int16') as stream:
                while chunk := audio.readframes(1024):
                    stream.write(chunk)


class OpenWake:
    def __init__(self, model='hey_jarvis', threshold=0.5):
        if not 0 < threshold <= 1:
            raise ValueError('Invalid wake threshold')
        from openwakeword.model import Model
        self.model = Model(wakeword_models=[model], inference_framework='onnx')
        self.threshold = threshold

    def __call__(self, frame):
        import numpy as np
        scores = self.model.predict(np.frombuffer(frame, dtype='<i2'))
        return any(score >= self.threshold for score in scores.values())

    def reset(self):
        self.model.reset()


def run_microphone(pipeline):
    import sounddevice as sd
    from voice import State
    from runtime import deliver_due
    # Pause capture before transcription and playback; reopen to discard stale audio.
    original = pipeline.stt
    stream = sd.RawInputStream(samplerate=16000, channels=1, dtype='int16', blocksize=1280)

    class PausingSTT:
        def transcribe(self, pcm):
            stream.abort()
            return original.transcribe(pcm)

    pipeline.stt = PausingSTT()
    try:
        stream.start()
        while True:
            if pipeline.state == State.IDLE and not pipeline.events.empty():
                stream.abort()
                pipeline.process_event()
                stream.start()
            if pipeline.state == State.IDLE and pipeline.brain.companion.due():
                stream.abort()
                try:
                    deliver_due(pipeline.brain.companion, lambda label: pipeline.tts.speak('Reminder: ' + label))
                finally:
                    if hasattr(pipeline.wake, 'reset'):
                        pipeline.wake.reset()
                    time.sleep(0.15)
                    stream.start()
            frame, overflow = stream.read(1280)
            if overflow:
                raise RuntimeError('Microphone overflow; restart voice mode')
            try:
                pipeline.feed(bytes(frame))
            finally:
                if not stream.active:
                    time.sleep(0.15)
                    stream.start()

    finally:
        pipeline.stt = original
        stream.close()
