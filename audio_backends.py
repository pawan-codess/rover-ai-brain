"""Optional offline audio engines; imports are lazy for text-only use."""
import json
import re
import subprocess
import time
from pathlib import Path


class VoskSTT:
    def __init__(self, model_path):
        if not Path(model_path).is_dir():
            raise ValueError(f'Vosk model directory is missing: {model_path}')
        from vosk import Model, KaldiRecognizer
        self.model = Model(str(model_path))
        self.recognizer = KaldiRecognizer

    def transcribe(self, pcm):
        recognizer = self.recognizer(self.model, 16000)
        parts = []
        for start in range(0, len(pcm), 8000):
            if recognizer.AcceptWaveform(pcm[start:start + 8000]):
                parts.append(json.loads(recognizer.Result()).get('text', ''))
        parts.append(json.loads(recognizer.FinalResult()).get('text', ''))
        return ' '.join(filter(None, parts))


class WhisperSTT:
    def __init__(self, model_path, threads=2):
        if not 1 <= threads <= 16:
            raise ValueError('Whisper threads must be between 1 and 16.')
        path = Path(model_path).resolve()
        for filename in ('model.bin', 'config.json', 'tokenizer.json'):
            if not (path / filename).is_file():
                raise ValueError(f'Whisper model is missing {filename} in {path}.')
        from faster_whisper import WhisperModel
        self.model = WhisperModel(str(path), device='cpu', compute_type='int8',
                                  cpu_threads=threads, local_files_only=True)

    def transcribe(self, pcm):
        import numpy as np
        samples = np.frombuffer(pcm, dtype='<i2').astype(np.float32) / 32768
        segments, _ = self.model.transcribe(samples, language='en', beam_size=1,
                                            condition_on_previous_text=False)
        return ' '.join(segment.text.strip() for segment in segments).strip()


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

    try:
        sd.check_input_settings(samplerate=16000, channels=1, dtype='int16')
        sd.query_devices(kind='output')
        _capture(pipeline, sd)
    except sd.PortAudioError as exc:
        raise RuntimeError(f'Audio device unavailable or disconnected: {exc}') from exc


def _capture(pipeline, sd):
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
        overflows = 0
        while True:
            if pipeline.state == State.IDLE and not pipeline.events.empty():
                stream.abort()
                pipeline.process_event()
                time.sleep(0.15)
                stream.start()
            if pipeline.state == State.IDLE and pipeline.brain.companion.due():
                stream.abort()
                deliver_due(pipeline.brain.companion, lambda label: pipeline.speak_idle('Reminder: ' + label))
                if hasattr(pipeline.wake, 'reset'):
                    pipeline.wake.reset()
                time.sleep(0.15)
                stream.start()
            frame, overflow = stream.read(1280)
            if overflow:
                overflows += 1
                pipeline.reset_capture()
                if overflows >= 3:
                    raise RuntimeError('Repeated microphone overflow. Close other audio apps and retry.')
                stream.abort()
                stream.start()
                continue
            overflows = 0
            pipeline.feed(bytes(frame))
            if not stream.active:
                time.sleep(0.15)
                stream.start()

    finally:
        pipeline.stt = original
        stream.close()
