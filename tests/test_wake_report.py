from tools.train_wake import report


def test_held_out_acceptance_counts_distinct_false_wakes(tmp_path):
    model = tmp_path / 'fixture.onnx'
    model.touch()
    scores = {
        'positive': [0.7] * 18 + [0.3] * 2,
        'negative': [[0.7, 0.7, 0.7, 0.1, 0.7, 0.7]],
        'negative_seconds': 3600,
    }
    rejected = report(scores, model, 0.5, 2)
    assert rejected['missed_clips'] == 2
    assert rejected['false_activations_per_hour'] == 2
    assert rejected['accepted'] is False
    scores['negative'][0] = [0.7, 0.7, 0.7]
    assert report(scores, model, 0.5, 2)['accepted'] is True
    scores['negative_seconds'] = 3599
    assert report(scores, model, 0.5, 2)['accepted'] is False


def test_calibration_details_match_default_totals(tmp_path, monkeypatch, capsys):
    import json
    import sys

    from tools import train_wake

    model = tmp_path / 'hey_rover.onnx'
    model.touch()
    scores = {
        'positive': [0.49, 0.5],
        'positive_names': ['miss.wav', 'hit.wav'],
        'negative': [[0.99, 0.3, 0.4], [0.95, 0.6, 0.1, 0.5, 0.55]],
        'negative_names': ['quiet.wav', 'false.wav'],
        'negative_seconds': 3600,
    }

    def fixture(directory, supplied_model, consecutive):
        assert directory == tmp_path / 'calibration'
        assert supplied_model == model
        assert consecutive == 2
        return scores

    monkeypatch.setattr(train_wake, 'wake_scores', fixture)
    args = ['train_wake', str(tmp_path), str(model), '--calibrate', '--consecutive', '2']
    monkeypatch.setattr(sys, 'argv', args)
    train_wake.main()
    sweep = json.loads(capsys.readouterr().out)
    assert len(sweep) == 8
    baseline = next(row for row in sweep if row['threshold'] == 0.5)
    assert 'missed_positive_clips' not in baseline

    monkeypatch.setattr(sys, 'argv', [*args, '--clip-details', '--threshold', '0.50'])
    train_wake.main()
    (detail,) = json.loads(capsys.readouterr().out)
    assert detail.pop('missed_positive_clips') == [{'filename': 'miss.wav', 'score': 0.49}]
    assert detail.pop('false_triggering_negative_clips') == [
        {'filename': 'false.wav', 'score': 0.6, 'activations': 2}
    ]
    assert detail == baseline
    assert detail['missed_clips'] == detail['false_activation_clips'] == 1
    assert detail['false_activations'] == 2


def test_wav_replay_matches_live_frames_counts_and_resets(tmp_path, monkeypatch):
    import sys
    import wave
    from types import SimpleNamespace

    import pytest

    from rover.audio.wake import WAKE_FRAME_SAMPLES, OpenWake
    from tools.train_wake import report, wake_scores

    np = pytest.importorskip('numpy')
    model = tmp_path / 'fixture.onnx'
    model.touch()
    resets = []
    inputs = []

    class FixtureModel:
        def __init__(self, **kwargs):
            pass

        def reset(self):
            resets.append(len(inputs))

        def predict(self, samples):
            assert len(samples) == WAKE_FRAME_SAMPLES
            inputs.append(int(samples[0]))
            return {'fixture': int(samples[0]) / 100}

    monkeypatch.setitem(sys.modules, 'openwakeword.model', SimpleNamespace(Model=FixtureModel))
    clips = {'positive': [70, 50, 40], 'negative': [65, 65, 65, 0, 80, 80]}
    for kind, values in clips.items():
        (tmp_path / kind).mkdir()
        with wave.open(str(tmp_path / kind / 'clip.wav'), 'wb') as wav:
            wav.setparams((1, 2, 16000, 0, 'NONE', ''))
            # A 10 ms fragment must not get padded into a live frame.
            pcm = np.repeat([*values, 99], WAKE_FRAME_SAMPLES).astype('<i2')[:-1120]
            wav.writeframes(pcm.tobytes())
    scores = wake_scores(tmp_path, model, 2)
    assert resets == [0, 3]
    assert inputs == clips['positive'] + clips['negative']
    row = report(scores, model, 0.5, 2)
    assert row['missed_clips'] == 0
    assert row['negative_hours'] == round(6 * 0.08 / 3600, 6)

    live = OpenWake(str(model), 0.5, 2)
    live.reset()
    decisions = []
    for value in clips['negative']:
        frame = np.full(WAKE_FRAME_SAMPLES, value, dtype='<i2').tobytes()
        decisions.append(live(frame))
    assert decisions == [False, True, True, False, False, True]
    assert row['false_activations'] == sum(
        current and not previous for previous, current in zip([False, *decisions], decisions)
    )
    live.reset()
    assert not live(frame)


def test_phrase_alignment_keeps_five_windows_near_speech_without_trimming():
    import pytest

    from rover.audio.wake import WAKE_FRAME_SAMPLES
    from tools.train_wake import _positive_windows

    np = pytest.importorskip('numpy')
    amplitudes = [0, 0, 900, 1300, 0, 1100, 500, *([0] * 16), 180]
    pcm = np.repeat(amplitudes, WAKE_FRAME_SAMPLES).astype('<i2').tobytes()
    frames = list(range(len(amplitudes) + 4))
    assert _positive_windows(frames, pcm, phrase_aligned=True) == [5, 6, 7, 8, 9]
    assert _positive_windows(frames, pcm, phrase_aligned=False) == frames[-5:]


def test_train_only_refuses_existing_onnx(tmp_path, monkeypatch, capsys):
    import sys

    import pytest

    from tools.train_wake import main

    model = tmp_path / 'existing.onnx'
    model.write_bytes(b'original')
    monkeypatch.setattr(
        sys, 'argv', ['train_wake', str(tmp_path), str(model), '--train-only', '--phrase-aligned']
    )
    with pytest.raises(SystemExit, match='2'):
        main()
    assert 'Output already exists' in capsys.readouterr().err
    assert model.read_bytes() == b'original'
