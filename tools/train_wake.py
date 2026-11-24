"""Train and evaluate a small openWakeWord ONNX head using separate WAV datasets."""

import argparse
import json
from pathlib import Path

from tools.metrics import read_pcm

FRAME = 1280
WINDOW = 12


def windows(extractor, pcm):
    import numpy as np

    samples = np.frombuffer(pcm, dtype='<i2')
    extractor.reset()
    padded = np.pad(samples, (FRAME * WINDOW, FRAME * 4))
    data = []
    for start in range(0, len(padded) - FRAME + 1, FRAME):
        extractor(padded[start : start + FRAME])
        if start >= FRAME * WINDOW:
            data.append(extractor.get_features(WINDOW)[0])
    return np.asarray(data)


def fit(directory, extractor, model):
    import numpy as np
    from onnx import TensorProto, checker, helper, numpy_helper, save
    from sklearn.linear_model import LogisticRegression

    examples, labels = [], []
    for kind in ('positive', 'negative'):
        paths = sorted((directory / kind).glob('*.wav'))
        if not paths:
            raise ValueError(f'No WAV files in {directory / kind}')
        for path in paths:
            frames = windows(extractor, read_pcm(path, bounded=True))
            chosen = frames[-5:] if kind == 'positive' else frames[::2]
            examples.extend(chosen.reshape(len(chosen), -1))
            labels.extend([kind == 'positive'] * len(chosen))
    classifier = LogisticRegression(class_weight='balanced', max_iter=500)
    classifier.fit(examples, labels)
    # Emphasize confusing training negatives without inspecting the held-out splits.
    examples = np.asarray(examples)
    labels = np.asarray(labels, dtype=bool)
    confidence = classifier.predict_proba(examples)[:, 1]
    weights = np.ones(len(labels))
    hard_cutoff = np.quantile(confidence[~labels], 0.8)
    weights[(~labels) & (confidence >= hard_cutoff)] = 4
    classifier.fit(examples, labels, sample_weight=weights)
    graph = helper.make_graph(
        [
            helper.make_node('Flatten', ['embedding'], ['features'], axis=1),
            helper.make_node('Gemm', ['features', 'weights', 'bias'], ['logit']),
            helper.make_node('Sigmoid', ['logit'], ['score']),
        ],
        'hey_rover',
        [helper.make_tensor_value_info('embedding', TensorProto.FLOAT, [1, WINDOW, 96])],
        [helper.make_tensor_value_info('score', TensorProto.FLOAT, [1, 1])],
        [
            numpy_helper.from_array(classifier.coef_.T.astype(np.float32), 'weights'),
            numpy_helper.from_array(classifier.intercept_.astype(np.float32), 'bias'),
        ],
    )
    network = helper.make_model(graph, opset_imports=[helper.make_opsetid('', 13)], ir_version=8)
    checker.check_model(network)
    model.parent.mkdir(parents=True, exist_ok=True)
    save(network, model)


def wake_scores(directory, model, consecutive=1):
    import numpy as np
    from openwakeword.model import Model

    detector = Model(wakeword_models=[str(model)], inference_framework='onnx')
    scores = {}
    for kind in ('positive', 'negative'):
        scores[kind] = []
        for path in sorted((directory / kind).glob('*.wav')):
            detector.reset()
            pcm = np.frombuffer(read_pcm(path, bounded=True), dtype='<i2')
            padded = np.pad(pcm, (WINDOW * FRAME, 4 * FRAME))
            frames = [
                max(detector.predict(padded[i : i + FRAME]).values())
                for i in range(0, len(padded) - FRAME + 1, FRAME)
            ]
            score = max(
                min(frames[i : i + consecutive]) for i in range(len(frames) - consecutive + 1)
            )
            scores[kind].append(float(score))
        if not scores[kind]:
            raise ValueError(f'No evaluation WAV files in {directory / kind}')
    return scores


def report(scores, model, threshold, consecutive):
    return {
        'threshold': threshold,
        'consecutive': consecutive,
        'negative_clips': len(scores['negative']),
        'positive_clips': len(scores['positive']),
        'false_activation_clips': sum(score >= threshold for score in scores['negative']),
        'missed_clips': sum(score < threshold for score in scores['positive']),
        'onnx_bytes': model.stat().st_size,
    }


def calibrate(directory, model, consecutive):
    scores = wake_scores(directory, model, consecutive)
    thresholds = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]
    return [report(scores, model, threshold, consecutive) for threshold in thresholds]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('model', type=Path)
    parser.add_argument('--threshold', type=float, default=0.5)
    parser.add_argument('--consecutive', type=int, choices=range(1, 6), default=1)
    parser.add_argument('--calibrate', action='store_true')
    parser.add_argument('--evaluate-only', action='store_true')
    args = parser.parse_args()

    if not 0 < args.threshold <= 1:
        parser.error('Threshold must be greater than zero and at most one.')
    if args.calibrate:
        print(
            json.dumps(
                calibrate(args.dataset / 'calibration', args.model, args.consecutive), indent=2
            )
        )
        return
    if not args.evaluate_only:
        from openwakeword.utils import AudioFeatures

        fit(args.dataset / 'train', AudioFeatures(inference_framework='onnx'), args.model)
    scores = wake_scores(args.dataset / 'eval', args.model, args.consecutive)
    print(json.dumps(report(scores, args.model, args.threshold, args.consecutive), indent=2))


if __name__ == '__main__':
    main()
