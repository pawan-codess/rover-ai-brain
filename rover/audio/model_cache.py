"""Load voice engines on first use and release them on the capture thread."""

import time


class ModelCache:
    def __init__(self, factory, idle_seconds):
        self.factory = factory
        self.idle_seconds = idle_seconds
        self.engine = None
        self.last_used = None

    def get(self):
        if self.engine is None:
            self.engine = self.factory()
        return self.engine

    def used(self):
        self.last_used = time.monotonic()

    def expire(self, now):
        if self.last_used is not None and now - self.last_used >= self.idle_seconds:
            self.engine = self.last_used = None
            return True
        return False


class CachedSTT(ModelCache):
    def transcribe(self, pcm):
        try:
            return self.get().transcribe(pcm)
        finally:
            self.used()


class CachedTTS(ModelCache):
    def synthesize(self, text):
        try:
            return self.get().synthesize(text)
        finally:
            self.used()

    def speak(self, text):
        from rover.audio.tts import play_wav

        play_wav(self.synthesize(text))
