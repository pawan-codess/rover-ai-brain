"""Bounded model stream reading and phrase playback."""

import http.client
import queue
import re
import threading
import time

from rover.text_normalize import validate_reply

PROVIDER_ERRORS = (
    OSError,
    ValueError,
    KeyError,
    IndexError,
    TypeError,
    AttributeError,
    http.client.HTTPException,
)


class StreamPlaybackError(RuntimeError):
    """A failure from the audio device, distinct from a provider failure."""


_PUNCTUATION = re.compile(r'[.!?](?=\s|$)')
_ABBREVIATION = re.compile(
    r'(?:\b(?:mr|mrs|ms|dr|prof|st|jr|sr|vs|etc|e\.g|i\.e)|\b[a-z])\.$', re.I
)


def _sentence_end(text):
    for match in _PUNCTUATION.finditer(text):
        end = match.end()
        if match[0] != '.':
            return end
        if end == len(text) and end > 1 and text[end - 2].isdigit():
            continue  # A later delta may turn this into a decimal.
        if not _ABBREVIATION.search(text[:end]):
            return end
    return None


def speak_stream(deltas, speak, *, on_interrupt=None):
    """Speak complete bounded phrases and return only the text delivered."""
    pending = ''
    spoken = []
    try:
        for delta in deltas:
            pending += delta
            while pending:
                end = _sentence_end(pending)
                if end and end <= 300:
                    split = end
                    while adjacent := _sentence_end(pending[split:]):
                        if split + adjacent > 160:
                            break
                        split += adjacent
                elif len(pending) > 300:
                    split = pending.rfind(' ', 0, 301)
                    if split <= 0:
                        raise ValueError('Unbroken model stream phrase.')
                else:
                    break
                phrase, pending = pending[:split].strip(), pending[split:].lstrip()
                if phrase:
                    try:
                        speak(phrase)
                    except Exception as exc:
                        raise StreamPlaybackError(str(exc)) from exc
                    spoken.append(phrase)
    except PROVIDER_ERRORS as exc:
        if not spoken:
            raise
        if on_interrupt is not None:
            on_interrupt(exc, partial=True)
        return validate_reply(' '.join(spoken))
    if pending.strip():
        try:
            speak(pending.strip())
        except Exception as exc:
            raise StreamPlaybackError(str(exc)) from exc
        spoken.append(pending.strip())
    return validate_reply(' '.join(spoken))


def timed_stream(deltas, speak, name, *, diagnostics=None, on_interrupt=None, deadline=None):
    """Read network text on a bounded worker while playback stays on the audio thread."""
    messages = queue.Queue(maxsize=32)
    stopped = threading.Event()
    began_speech = False

    def send(event, message):
        while not stopped.is_set():
            try:
                messages.put((event, message), timeout=0.05)
                return True
            except queue.Full:
                continue
        return False

    def read():
        started = time.monotonic()
        first = True
        try:
            for delta in deltas:
                if first:
                    elapsed = (time.monotonic() - started) * 1000
                    if not send('timing', f'{name} first text delta: {elapsed:.0f} ms'):
                        return
                    first = False
                if not send('text', delta):
                    return
            elapsed = (time.monotonic() - started) * 1000
            send('timing', f'{name} network stream complete: {elapsed:.0f} ms')
            send('done', None)
        except Exception as exc:
            send('error', exc)
        finally:
            deltas.close()

    def observed():
        deferred = None
        while True:
            remaining = None if deadline is None else deadline - time.monotonic()
            if began_speech and deadline is not None:
                remaining = 5.0
            if remaining is not None and remaining <= 0:
                raise TimeoutError('Cloud first-phrase deadline exceeded.')
            try:
                if deferred is not None:
                    event, value = deferred
                    deferred = None
                else:
                    event, value = messages.get(timeout=remaining)
            except queue.Empty as exc:
                stage = (
                    'stream stalled after speech began' if began_speech else 'first-phrase deadline'
                )
                raise TimeoutError(f'Model {stage}.') from exc
            if event == 'text':
                chunks = [value]
                for _ in range(31):
                    try:
                        next_event, next_value = messages.get_nowait()
                    except queue.Empty:
                        break
                    if next_event != 'text':
                        deferred = (next_event, next_value)
                        break
                    chunks.append(next_value)
                yield ''.join(chunks)
            elif event == 'error':
                raise value
            elif event == 'done':
                return
            elif diagnostics:
                diagnostics(event, value)

    def play(phrase):
        nonlocal began_speech
        began_speech = True
        speak(phrase)

    def interrupted(exc, *, partial):
        if on_interrupt is not None:
            on_interrupt(exc, partial=partial)
        elif diagnostics:
            diagnostics('error', f'{name} stream interrupted. Kept the spoken portion.')

    worker = threading.Thread(target=read, daemon=True, name='rover-model-stream')
    worker.start()
    try:
        return speak_stream(observed(), play, on_interrupt=interrupted)
    finally:
        stopped.set()
