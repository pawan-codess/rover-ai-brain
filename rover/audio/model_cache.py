"""Warm speech engines in the background and release them on the capture thread."""

import time
from concurrent.futures import Future
from threading import Thread


class ModelCache:
    def __init__(self, factory, idle_seconds):
        self.factory = factory
        self.idle_seconds = idle_seconds
        self.engine = None
        self.loading = None
        self.last_used = None

    def prepare(self):
        if self.engine is not None or self.loading is not None:
            return
        result = self.loading = Future()
        self.used()

        def load():
            try:
                result.set_result(self.factory())
            except BaseException as exc:
                result.set_exception(exc)

        Thread(target=load, name='rover-model-load').start()

    def get(self):
        if self.loading is not None:
            try:
                self.engine = self.loading.result()
            finally:
                self.loading = None
        if self.engine is None:
            self.engine = self.factory()
        return self.engine

    @property
    def retained(self):
        return self.loading is not None or self.engine is not None

    def used(self):
        self.last_used = time.monotonic()

    def expire(self, now):
        if (
            self.retained
            and self.last_used is not None
            and now - self.last_used >= self.idle_seconds
            and (self.loading is None or self.loading.done())
        ):
            self.loading = self.engine = self.last_used = None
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
