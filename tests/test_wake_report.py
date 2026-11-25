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
