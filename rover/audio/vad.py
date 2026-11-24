import math
import struct
from collections import deque
from functools import cache


@cache
def _numpy():
    try:
        import numpy
    except ImportError:
        return None
    return numpy


def _square_sum(frame: bytes) -> int:
    np = _numpy()
    if np is None:
        return sum(sample**2 for (sample,) in struct.iter_unpack('<h', frame))
    samples = np.frombuffer(frame, dtype='<i2')
    return int(np.einsum('i,i->', samples, samples, dtype=np.int64))


def energy_vad(frame: bytes, threshold: int = 500) -> bool:
    """Baseline amplitude detector, not a learned speech classifier."""
    if not frame or len(frame) % 2:
        return False
    return _square_sum(frame) >= threshold**2 * (len(frame) // 2)


class AdaptiveEnergyVAD:
    """Estimate an ambient RMS floor from six quiet idle frames (~480 ms)."""

    def __init__(self, base_threshold: int = 500) -> None:
        if not 100 <= base_threshold <= 3000:
            raise ValueError('Invalid energy threshold.')
        self.base = base_threshold
        self.samples = deque(maxlen=6)
        self.threshold = self.base
        self.noise_floor = None

    def observe_ambient(self, frame: bytes) -> None:
        rms = math.sqrt(_square_sum(frame) / (len(frame) // 2))
        # Exclude loud transients and use the quieter half of observed frames.
        if rms <= 1000:
            self.samples.append(rms)
        if len(self.samples) == self.samples.maxlen:
            levels = sorted(self.samples)
            self.noise_floor = round(levels[2])
            self.threshold = max(self.base, min(3000, round(3 * levels[2])))

    def __call__(self, frame: bytes) -> bool:
        return energy_vad(frame, self.threshold)

    def reset(self) -> None:
        self.samples.clear()
        self.noise_floor = None
        self.threshold = self.base


class SileroVAD:
    def __init__(self, threshold: float = 0.5) -> None:
        import torch
        from silero_vad import load_silero_vad

        if not 0 < threshold <= 1:
            raise ValueError('Invalid threshold')
        self.torch = torch
        self.np = _numpy()
        self.model = load_silero_vad(onnx=True)
        self.threshold = threshold
        self.pending = b''
        self.last = False

    def reset(self) -> None:
        self.model.reset_states()
        self.pending = b''
        self.last = False

    def _samples(self, chunk: bytes):
        samples = self.np.frombuffer(chunk, dtype='<i2').astype(self.np.float32)
        samples *= 1 / 32768
        return self.torch.from_numpy(samples)

    def __call__(self, frame: bytes) -> bool:

        self.pending += frame
        detected = False
        processed = False
        while len(self.pending) >= 1024:
            chunk, self.pending = self.pending[:1024], self.pending[1024:]
            with self.torch.no_grad():
                active = self.model(self._samples(chunk), 16000).item() >= self.threshold
            detected |= active
            processed = True
        if processed:
            self.last = detected
        return self.last
