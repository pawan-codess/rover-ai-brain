"""Optional neural audio backends; models loaded once, never implicitly downloaded."""
import io
import wave
from pathlib import Path

class PiperTTS:
    def __init__(self, model):
        path = Path(model)
        if not path.is_file() or not Path(str(path) + '.json').is_file():
            raise ValueError(f'Piper requires an ONNX voice and its adjacent .onnx.json file: {path}')
        from piper import PiperVoice
        self.voice = PiperVoice.load(str(path))
    def synthesize(self, text):
        out = io.BytesIO()
        with wave.open(out, 'wb') as wav:
            self.voice.synthesize_wav(text[:2000], wav)
        return out.getvalue()
    def speak(self, text):
        import sounddevice as sd
        with wave.open(io.BytesIO(self.synthesize(text))) as wav:
            with sd.RawOutputStream(samplerate=wav.getframerate(), channels=wav.getnchannels(), dtype='int16') as stream:
                while chunk := wav.readframes(1024):
                    stream.write(chunk)

class SileroVAD:
    def __init__(self, threshold=0.5):
        import torch
        from silero_vad import load_silero_vad
        if not 0 < threshold <= 1:
            raise ValueError('Invalid threshold')
        self.torch = torch
        self.model = load_silero_vad(onnx=True)
        self.threshold = threshold
        self.pending = b''
        self.last = False
    def reset(self):
        self.model.reset_states()
        self.pending = b''
        self.last = False
    def __call__(self, frame):
        import struct
        self.pending += frame
        hits = []
        while len(self.pending) >= 1024:
            chunk, self.pending = self.pending[:1024], self.pending[1024:]
            samples = [x[0]/32768 for x in struct.iter_unpack('<h', chunk)]
            with self.torch.no_grad():
                hits.append(self.model(self.torch.tensor(samples, dtype=self.torch.float32), 16000).item() >= self.threshold)
        if hits:
            self.last = any(hits)
        return self.last
