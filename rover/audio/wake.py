class OpenWake:
    def __init__(self, model: str = 'hey_jarvis', threshold: float = 0.5) -> None:
        if not 0 < threshold <= 1:
            raise ValueError('Invalid wake threshold')
        from openwakeword.model import Model

        self.model = Model(wakeword_models=[model], inference_framework='onnx')
        self.threshold = threshold

    def __call__(self, frame: bytes) -> bool:
        import numpy as np

        scores = self.model.predict(np.frombuffer(frame, dtype='<i2'))
        return any(score >= self.threshold for score in scores.values())

    def reset(self) -> None:
        self.model.reset()
