import os
from pathlib import Path


def default_wake_model() -> str:
    data = Path(os.environ.get('LOCALAPPDATA') or Path.home() / '.local' / 'share')
    return os.getenv('ROVER_WAKE_MODEL') or str(
        data / 'ROVER' / 'models' / 'wake' / 'hey_rover.onnx'
    )


def wake_phrase(model: str) -> str:
    stem = Path(model).stem.lower()
    if stem == 'hey_rover':
        return 'Hey Rover'
    if stem.startswith('hey_jarvis'):
        return 'Hey Jarvis (testing)'
    return stem.replace('_', ' ')


class OpenWake:
    def __init__(self, model: str | None = None, threshold: float = 0.5) -> None:
        if not 0 < threshold <= 1:
            raise ValueError('Invalid wake threshold')
        model = model or default_wake_model()
        if model.lower().endswith('.onnx') and not Path(model).is_file():
            raise ValueError(
                f'Wake model missing: {model}. Install the Hey Rover ONNX model. '
                'Use --wake-model hey_jarvis only for testing.'
            )
        from openwakeword.model import Model

        self.model = Model(wakeword_models=[model], inference_framework='onnx')
        self.threshold = threshold
        self.confidence = 0.0

    def __call__(self, frame: bytes) -> bool:
        import numpy as np

        scores = self.model.predict(np.frombuffer(frame, dtype='<i2'))
        self.confidence = float(max(scores.values(), default=0.0))
        return self.confidence >= self.threshold

    def reset(self) -> None:
        self.model.reset()
