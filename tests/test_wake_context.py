from rover.audio.wake import WAKE_FRAME_BYTES, consecutive_hits
from tools.wake_context import _replay


class MockWake:
    consecutive = 2

    def reset(self):
        self.hits = self.age = 0

    def __call__(self, frame):
        self.age += 1
        score = frame[0] / 100 if self.age > 5 else 0
        self.hits = consecutive_hits(self.hits, score, 0.5)
        return self.hits >= self.consecutive


def frames(*values):
    return tuple(bytes([value]) * WAKE_FRAME_BYTES for value in values)


def test_mock_short_phrase_recovers_with_context():
    clips = [(True, frames(0, 90, 90, 0)), (False, frames(90, 90, 0))]
    room = frames(*([0] * 15))
    cold = _replay(MockWake(), 'cold', clips, ())
    assert cold['missed_clips'] == 1
    assert cold['negative_false_wakes'] == 0
    warmed = _replay(MockWake(), 'room_replay', clips, room)
    live = _replay(MockWake(), 'live_pipeline_replay', clips, room)
    assert live == warmed
    assert live['missed_clips'] == 0
    assert live['negative_false_wakes'] == 1
    assert live['room_false_wakes'] == 0


def test_mock_room_wakes_are_counted_and_can_block_the_live_phrase():
    room = frames(*([0] * 15), 90, 90, 90, 0, 90, 90, 0)
    clips = [(True, frames(90, 90, 0))]
    warmed = _replay(MockWake(), 'room_replay', clips, room)
    live = _replay(MockWake(), 'live_pipeline_replay', clips, room)
    assert warmed['room_false_wakes'] == 2
    assert warmed['missed_clips'] == 0
    assert live['room_false_wakes'] == 1
    assert live['missed_clips'] == live['positives_blocked_by_room_wake'] == 1
    assert live['room_seconds_replayed'] < warmed['room_seconds_replayed']
