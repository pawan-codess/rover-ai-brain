import struct
from types import SimpleNamespace

import pytest

from rover.audio.pipeline import State, VoicePipeline
from rover.audio.vad import energy_vad

LOUD = struct.pack('<h', 2000) * 1280
QUIET = bytes(2560)


class Brain:
    def respond(self, text):
        return 'reply: ' + text


class STT:
    def transcribe(self, pcm):
        assert pcm.startswith(LOUD)
        return 'hello'


class TTS:
    def __init__(self):
        self.spoken = []

    def speak(self, text):
        self.spoken.append(text)


def make(stt=None):
    return VoicePipeline(
        Brain(),
        stt or STT(),
        TTS(),
        lambda f: f == LOUD,
        silence_frames=2,
        max_frames=4,
        followup_seconds=0,
    )


def test_turn():
    p = make()
    assert p.feed(QUIET) is None
    p.feed(LOUD)
    assert p.state == State.LISTENING
    p.feed(LOUD)
    p.feed(QUIET)
    assert p.feed(QUIET) == 'reply: hello'
    assert p.tts.spoken == ['reply: hello']
    assert p.state == State.IDLE


def test_no_speech():
    p = make()
    p.feed(LOUD)
    p.feed(QUIET)
    assert p.feed(QUIET) is None
    assert p.state == State.IDLE
    assert not p.tts.spoken


def test_max_duration():
    p = make()
    p.feed(LOUD)
    for _ in range(3):
        assert p.feed(LOUD) is None
    assert p.feed(LOUD) == 'reply: hello'


def test_error_reset():
    class Broken:
        def transcribe(self, pcm):
            raise RuntimeError('failed')

    p = make(Broken())
    p.feed(LOUD)
    p.feed(LOUD)
    p.feed(QUIET)
    with pytest.raises(RuntimeError):
        p.feed(QUIET)
    assert p.state == State.IDLE
    assert not p.frames


def test_vad():
    assert energy_vad(LOUD)
    assert not energy_vad(QUIET)
    assert not energy_vad(b'x')
    with pytest.raises(ValueError):
        make().feed(b'x')


def test_followup_without_wake_and_timeout():
    now = [0]
    transcript = iter(['hello', 'stop', 'hello'])

    class STT:
        def transcribe(self, pcm):
            return next(transcript)

    pipeline = VoicePipeline(
        Brain(),
        STT(),
        TTS(),
        lambda frame: frame == LOUD,
        silence_frames=1,
        max_frames=4,
        clock=lambda: now[0],
    )
    pipeline.feed(LOUD)
    pipeline.feed(LOUD)
    assert pipeline.feed(QUIET) == 'reply: hello'
    assert pipeline.state == State.LISTENING
    pipeline.feed(LOUD)
    assert pipeline.feed(QUIET) == 'reply: stop'
    assert pipeline.state == State.IDLE
    pipeline.feed(LOUD)
    pipeline.feed(LOUD)
    pipeline.feed(QUIET)
    now[0] = 8
    pipeline.feed(QUIET)
    assert pipeline.state == State.IDLE


def test_mock_diagnostics_and_followup_start_after_playback(monkeypatch):
    now = [0.0]
    events = []

    class MockSTT:
        def transcribe(self, pcm):
            assert LOUD in pcm
            return 'hello'

    class MockTTS:
        def synthesize(self, text):
            now[0] += 0.1
            return b'not a real wav'

    def playback(data, *, on_start):
        now[0] += 0.05
        on_start()
        now[0] += 2

    monkeypatch.setattr('rover.audio.tts.play_wav', playback)
    p = VoicePipeline(
        Brain(),
        MockSTT(),
        MockTTS(),
        lambda f: f == LOUD,
        silence_frames=2,
        onset_frames=38,
        clock=lambda: now[0],
        diagnostics=lambda event, message, **details: events.append((event, message)),
    )
    p.feed(LOUD)
    for _ in range(12):
        p.feed(QUIET)
    assert p.state == State.LISTENING
    p.feed(LOUD)
    for _ in range(2):
        now[0] += 0.08
        p.feed(QUIET)
    assert ('wake', 'Wake word detected.') in events
    assert ('you', 'hello') in events
    assert ('rover', 'reply: hello') in events
    assert ('timing', 'Endpoint after last voiced frame: 160 ms') in events
    assert ('timing', 'Last voiced frame to first device write: 310 ms') in events
    assert p.followup_until == pytest.approx(now[0] + 8)


def test_mock_empty_transcription_reports_and_recovers():
    class EmptySTT:
        def transcribe(self, pcm):
            return ' '

    events = []
    p = VoicePipeline(
        Brain(),
        EmptySTT(),
        TTS(),
        lambda f: f == LOUD,
        silence_frames=1,
        diagnostics=lambda event, *_a, **_kw: events.append(event),
    )
    for frame in (LOUD, LOUD, QUIET):
        p.feed(frame)
    assert 'no transcript' in events
    assert not p.tts.spoken
    assert p.state == State.IDLE


def test_mock_noisy_room_allows_short_pause_and_trims_trailing_silence():
    ambient = struct.pack('<h', 250) * 1280
    quiet_speech = struct.pack('<h', 850) * 1280
    heard = []

    class MockSTT:
        def transcribe(self, pcm):
            heard.append(pcm)
            return 'hello'

    p = VoicePipeline(
        Brain(),
        MockSTT(),
        TTS(),
        lambda frame: frame == LOUD,
        silence_frames=10,
        onset_frames=38,
        followup_seconds=0,
    )
    for _ in range(6):
        p.feed(ambient)
    p.feed(LOUD)
    p.feed(quiet_speech)
    for _ in range(5):
        assert p.feed(ambient) is None
    p.feed(quiet_speech)
    for _ in range(9):
        assert p.feed(ambient) is None
    assert p.feed(ambient) == 'reply: hello'
    assert heard == [quiet_speech + ambient * 5 + quiet_speech + ambient * 2]


@pytest.mark.parametrize(('silence_frames', 'ends_before_resume'), [(8, True), (10, False)])
def test_synthetic_endpoint_tradeoff_at_720ms_pause(silence_frames, ends_before_resume):
    p = VoicePipeline(
        Brain(),
        STT(),
        TTS(),
        lambda frame: frame == LOUD,
        silence_frames=silence_frames,
        followup_seconds=0,
    )
    p.feed(LOUD)
    p.feed(LOUD)
    for _ in range(9):
        p.feed(QUIET)
    assert bool(p.tts.spoken) is ends_before_resume
    if not ends_before_resume:
        assert p.state == State.LISTENING
        p.feed(LOUD)
        for _ in range(10):
            p.feed(QUIET)
        assert p.tts.spoken == ['reply: hello']


def test_mock_empty_transcript_gets_one_retry_without_another_wake():
    class EmptySTT:
        def transcribe(self, pcm):
            return ''

    p = VoicePipeline(
        Brain(),
        EmptySTT(),
        TTS(),
        lambda f: f == LOUD,
        silence_frames=1,
        recover=True,
        clock=lambda: 0.0,
    )
    for frame in (LOUD, LOUD, QUIET):
        p.feed(frame)
    assert p.state == State.LISTENING
    assert p.followup_until == 4
    for frame in (LOUD, QUIET):
        p.feed(frame)
    assert p.state == State.IDLE
    assert p.followup_until is None


@pytest.mark.parametrize('followup', [False, True])
def test_soft_speech_start_keeps_400_ms_before_detection(followup):
    from rover.audio.pipeline import PRE_ROLL_FRAMES
    from rover.audio.wake import WAKE_FRAME_BYTES

    quiet, loud = b'\0' * WAKE_FRAME_BYTES, b'\1' * WAKE_FRAME_BYTES
    heard = []
    pipeline = VoicePipeline(
        Brain(),
        SimpleNamespace(transcribe=lambda pcm: heard.append(len(pcm)) or 'hello'),
        SimpleNamespace(speak=lambda _: None),
        lambda frame: frame == loud,
        vad=lambda frame: frame == loud,
        silence_frames=1,
        onset_frames=40,
        followup_seconds=8 if followup else 0,
    )
    pipeline.set_state(State.LISTENING)
    if followup:
        pipeline.followup_until = pipeline.clock() + 8
    for frame in [quiet] * 10 + [loud, quiet]:
        pipeline.feed(frame)
    assert PRE_ROLL_FRAMES == 5
    assert heard == [(PRE_ROLL_FRAMES + 2) * WAKE_FRAME_BYTES]  # pre-roll, speech, pause
