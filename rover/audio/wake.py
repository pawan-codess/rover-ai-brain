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
