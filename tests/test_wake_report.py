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
