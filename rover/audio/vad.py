import math
import struct
from collections import deque


def energy_vad(frame: bytes, threshold: int = 500) -> bool:
    """Baseline amplitude detector, not a learned speech classifier."""
    if not frame or len(frame) % 2:
        return False
    return sum(x[0] ** 2 for x in struct.iter_unpack('<h', frame)) >= threshold**2 * (
        len(frame) // 2
    )


class AdaptiveEnergyVAD:
    """Estimate an ambient RMS floor from six quiet idle frames (~480 ms)."""

    def __init__(self, base_threshold=500):
        if not 100 <= base_threshold <= 3000:
            raise ValueError('Invalid energy threshold.')
        self.base = base_threshold
        self.samples = deque(maxlen=6)
        self.threshold = self.base

    def observe_ambient(self, frame):
        rms = math.sqrt(sum(x[0] ** 2 for x in struct.iter_unpack('<h', frame)) / (len(frame) // 2))
        # Exclude loud transients and use the quieter half of observed frames.
        if rms <= 1000:
            self.samples.append(rms)
        if len(self.samples) == self.samples.maxlen:
            levels = sorted(self.samples)
            self.threshold = max(self.base, min(3000, round(3 * levels[2])))

    def __call__(self, frame):
        return energy_vad(frame, self.threshold)

    def reset(self):
        self.samples.clear()
        self.threshold = self.base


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
            samples = [x[0] / 32768 for x in struct.iter_unpack('<h', chunk)]
            with self.torch.no_grad():
                hits.append(
                    self.model(self.torch.tensor(samples, dtype=self.torch.float32), 16000).item()
                    >= self.threshold
                )
        if hits:
            self.last = any(hits)
        return self.last
