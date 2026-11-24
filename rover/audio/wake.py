class OpenWake:
    def __init__(self, model: str = 'hey_jarvis', threshold: float = 0.5) -> None:
        if not 0 < threshold <= 1:
            raise ValueError('Invalid wake threshold')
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
