"""Train and evaluate a small openWakeWord ONNX head using separate WAV datasets."""

import argparse
import json
from pathlib import Path

from rover.audio.wake import (
    WAKE_FRAME_BYTES,
    WAKE_FRAME_SAMPLES,
    WAKE_SAMPLE_RATE,
    OpenWake,
    consecutive_hits,
)
from tools.metrics import read_pcm

FRAME = WAKE_FRAME_SAMPLES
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


def _phrase_end(pcm):
    """Estimate the final frame of the strongest speech bout in a one-phrase clip."""
    import numpy as np

    samples = np.frombuffer(pcm, dtype='<i2').astype(np.float64)
    rms = np.array(
        [np.sqrt(np.mean(samples[i : i + FRAME] ** 2)) for i in range(0, len(samples), FRAME)]
    )
    peak = rms.max()
    floor = np.percentile(rms, 20)
    cutoff = max(80, min(2.5 * floor, 0.35 * peak), 0.12 * peak)
    active = np.flatnonzero(rms >= cutoff)
    if not active.size:
        raise ValueError('No speech activity detected.')
    # Bridge up to two quiet frames within a phrase, while isolating distant noises.
    bouts = np.split(active, np.flatnonzero(np.diff(active) > 3) + 1)
    strongest = max(bouts, key=lambda bout: float(np.sum(rms[bout] ** 2)))
    return int(strongest[-1])


def _positive_windows(frames, pcm, *, phrase_aligned):
    if not phrase_aligned:
        return frames[-5:]
    end = _phrase_end(pcm)
    start = min(max(0, end - 1), len(frames) - 5)
    return frames[start : start + 5]


def fit(directory, extractor, model, *, phrase_aligned=False):
    import numpy as np
    from onnx import TensorProto, checker, helper, numpy_helper
    from sklearn.linear_model import LogisticRegression

    examples, labels = [], []
    for kind in ('positive', 'negative'):
        paths = sorted((directory / kind).glob('*.wav'))
        if not paths:
            raise ValueError(f'No WAV files in {directory / kind}')
        for path in paths:
            pcm = read_pcm(path, bounded=True)
            frames = windows(extractor, pcm)
            try:
                chosen = (
                    _positive_windows(frames, pcm, phrase_aligned=phrase_aligned)
                    if kind == 'positive'
                    else frames[::2]
                )
            except ValueError as exc:
                raise ValueError(f'{path.name}: {exc}') from exc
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
    with model.open('xb') as output:
        output.write(network.SerializeToString())


def _detection_score(frames, consecutive):
    return float(
        max(
            (min(frames[i : i + consecutive]) for i in range(len(frames) - consecutive + 1)),
            default=0.0,
        )
    )


def wake_scores(directory, model, consecutive=1):
    detector = OpenWake(str(model), consecutive=consecutive)
    scores = {'positive': [], 'negative': [], 'negative_seconds': 0.0}
    for kind in ('positive', 'negative'):
        scores[f'{kind}_names'] = []
        for path in sorted((directory / kind).glob('*.wav')):
            detector.reset()
            pcm = read_pcm(path, bounded=True)
            frames = []
            for start in range(0, len(pcm) - WAKE_FRAME_BYTES + 1, WAKE_FRAME_BYTES):
                detector(pcm[start : start + WAKE_FRAME_BYTES])
                frames.append(detector.confidence)
            if kind == 'negative':
                scores['negative_seconds'] += len(frames) * FRAME / WAKE_SAMPLE_RATE
            scores[f'{kind}_names'].append(path.name)
            if kind == 'positive':
                scores[kind].append(_detection_score(frames, consecutive))
            else:
                scores[kind].append(frames)
        if not scores[kind]:
            raise ValueError(f'No evaluation WAV files in {directory / kind}')
    return scores


def _activations(frames, threshold, consecutive):
    count = run = 0
    for value in frames:
        run = consecutive_hits(run, value, threshold)
        if run == consecutive:
            count += 1
    return count


def report(scores, model, threshold, consecutive, *, clip_details=False):
    events = [_activations(frames, threshold, consecutive) for frames in scores['negative']]
    missed = int(sum(score < threshold for score in scores['positive']))
    missed_rate = missed / len(scores['positive'])
    hours = scores['negative_seconds'] / 3600
    if not hours:
        raise ValueError('Negative recordings need at least one full 80 ms frame.')
    per_hour = sum(events) / hours
    limits = {
        'min_positive_clips': 20,
        'min_negative_hours': 1,
        'max_missed_rate': 0.1,
        'max_false_activations_per_hour': 1,
    }
    result = {
        'threshold': threshold,
        'consecutive': consecutive,
        'negative_clips': len(scores['negative']),
        'positive_clips': len(scores['positive']),
        'negative_hours': round(hours, 6),
        'false_activation_clips': sum(event > 0 for event in events),
        'false_activations': sum(events),
        'false_activations_per_hour': round(per_hour, 3),
        'missed_clips': missed,
        'missed_rate': round(missed_rate, 4),
        'acceptance_limits': limits,
        'accepted': (
            len(scores['positive']) >= limits['min_positive_clips']
            and hours >= limits['min_negative_hours']
            and missed_rate <= limits['max_missed_rate']
            and per_hour <= limits['max_false_activations_per_hour']
        ),
        'onnx_bytes': model.stat().st_size,
    }

    if clip_details:
        result['missed_positive_clips'] = [
            {'filename': name, 'score': float(score)}
            for name, score in zip(scores['positive_names'], scores['positive'], strict=True)
            if score < threshold
        ]
        result['false_triggering_negative_clips'] = [
            {'filename': name, 'score': _detection_score(frames, consecutive), 'activations': count}
            for name, frames, count in zip(
                scores['negative_names'], scores['negative'], events, strict=True
            )
            if count
        ]
    return result


def calibrate(directory, model, consecutive, *, detail_threshold=None):
    scores = wake_scores(directory, model, consecutive)
    if detail_threshold is not None:
        return [report(scores, model, detail_threshold, consecutive, clip_details=True)]
    thresholds = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]
    return [report(scores, model, threshold, consecutive) for threshold in thresholds]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('model', type=Path)
    parser.add_argument('--threshold', type=float, default=0.5)
    parser.add_argument('--consecutive', type=int, choices=range(1, 6), default=1)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--train-only', action='store_true')
    mode.add_argument('--calibrate', action='store_true')
    mode.add_argument('--evaluate-only', action='store_true')
    parser.add_argument(
        '--clip-details',
        action='store_true',
        help='With --calibrate, report only --threshold and list missed and false-triggering WAVs.',
    )
    parser.add_argument(
        '--phrase-aligned',
        action='store_true',
        help='Select positive windows near the estimated phrase end with --train-only.',
    )
    args = parser.parse_args()
    if args.phrase_aligned and not args.train_only:
        parser.error('--phrase-aligned requires --train-only.')
    if args.clip_details and not args.calibrate:
        parser.error('--clip-details requires --calibrate.')

    if not 0 < args.threshold <= 1:
        parser.error('Threshold must be greater than zero and at most one.')
    if args.calibrate:
        print(
            json.dumps(
                calibrate(
                    args.dataset / 'calibration',
                    args.model,
                    args.consecutive,
                    detail_threshold=args.threshold if args.clip_details else None,
                ),
                indent=2,
            )
        )
        return
    if not args.evaluate_only:
        if args.model.exists():
            parser.error(f'Output already exists: {args.model}. Choose a new ONNX path.')
        from openwakeword.utils import AudioFeatures

        fit(
            args.dataset / 'train',
            AudioFeatures(inference_framework='onnx'),
            args.model,
            phrase_aligned=args.phrase_aligned,
        )
        if args.train_only:
            print(json.dumps({'trained_model': str(args.model)}))
            return
    scores = wake_scores(args.dataset / 'eval', args.model, args.consecutive)
    print(json.dumps(report(scores, args.model, args.threshold, args.consecutive), indent=2))


if __name__ == '__main__':
    main()
