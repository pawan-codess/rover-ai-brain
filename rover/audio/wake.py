import os
from pathlib import Path

WAKE_SAMPLE_RATE = 16000
WAKE_FRAME_SAMPLES = 1280
WAKE_FRAME_BYTES = WAKE_FRAME_SAMPLES * 2


def consecutive_hits(hits, confidence, threshold):
    return hits + 1 if confidence >= threshold else 0


def model_directory() -> Path:
    data = Path(os.environ.get('LOCALAPPDATA') or Path.home() / '.local' / 'share')
    return data / 'ROVER' / 'models'


def default_wake_model() -> str:
    return os.getenv('ROVER_WAKE_MODEL') or str(model_directory() / 'wake' / 'hey_rover.onnx')


def wake_phrase(model: str) -> str:
    stem = Path(model).stem.lower()
    if stem == 'hey_rover':
        return 'Hey Rover'
    if stem.startswith('hey_jarvis'):
        return 'Hey Jarvis (testing)'
    return stem.replace('_', ' ')


class OpenWake:
    def __init__(self, model: str | None = None, threshold: float = 0.5, consecutive=1) -> None:
        if not 0 < threshold <= 1:
            raise ValueError('Invalid wake threshold')
        if not 1 <= consecutive <= 5:
            raise ValueError('Use 1–5 consecutive wake frames.')
        model = model or default_wake_model()
        if model.lower().endswith('.onnx') and not Path(model).is_file():
            raise ValueError(
                f'Wake model missing: {model}. Follow docs/HEY_ROVER.md, then copy the '
                'accepted hey_rover.onnx to that exact path. For microphone testing only, '
                'run python -m tools.voice_launcher --setup --test-jarvis once, then '
                'python -m tools.voice_launcher --test-jarvis.'
            )
        from openwakeword.model import Model

        self.model = Model(wakeword_models=[model], inference_framework='onnx')
        self.threshold = threshold
        self.confidence = 0.0
        self.consecutive = consecutive
        self.hits = 0

    def __call__(self, frame: bytes) -> bool:
        import numpy as np

        scores = self.model.predict(np.frombuffer(frame, dtype='<i2'))
        self.confidence = float(max(scores.values(), default=0.0))
        self.hits = consecutive_hits(self.hits, self.confidence, self.threshold)
        return self.hits >= self.consecutive

    def reset(self) -> None:
        self.hits = 0
        self.model.reset()
