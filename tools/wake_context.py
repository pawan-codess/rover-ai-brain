"""Compare cold, room-preceded, and live pipeline replay on calibration WAVs."""

import argparse
from pathlib import Path

from rover.audio.pipeline import State, VoicePipeline
from rover.audio.wake import WAKE_FRAME_BYTES, WAKE_FRAME_SAMPLES, WAKE_SAMPLE_RATE, OpenWake
from tools.metrics import read_pcm, report_json

MODES = ('cold', 'room_replay', 'live_pipeline_replay')
MIN_ROOM_FRAMES = 15


def _frames(pcm):
    return tuple(
        pcm[start : start + WAKE_FRAME_BYTES]
        for start in range(0, len(pcm) - WAKE_FRAME_BYTES + 1, WAKE_FRAME_BYTES)
    )


def compare_context(calibration, model, room_wav, *, threshold=0.5, consecutive=2, seed=0):
    import numpy as np

    room = _frames(read_pcm(room_wav, bounded=True))
    if len(room) < MIN_ROOM_FRAMES:
        raise ValueError('Use at least 1.2 seconds of wake-free room audio.')
    clips = []
    for kind in ('positive', 'negative'):
        paths = sorted((calibration / kind).glob('*.wav'))
        if not paths:
            raise ValueError(f'No calibration WAVs in {calibration / kind}.')
        for path in paths:
            audio = _frames(read_pcm(path, bounded=True))
            if not audio:
                raise ValueError(f'{path.name} needs at least one complete 80 ms frame.')
            clips.append((kind == 'positive', audio))

    previous_random = np.random.get_state()
    try:
        results = {}
        for mode in MODES:
            # openWakeWord 0.6 seeds its feature history with NumPy noise on reset.
            np.random.seed(seed)
            results[mode] = _replay(
                OpenWake(str(model), threshold, consecutive),
                mode,
                clips,
                () if mode == 'cold' else room,
            )
        return results
    finally:
        np.random.set_state(previous_random)


def _replay(detector, mode, clips, room):
    live = VoicePipeline(None, None, None, detector) if mode == 'live_pipeline_replay' else None
    positives = misses = room_wakes = negative_wakes = blocked = room_frames = 0

    for positive, clip in clips:
        positives += positive
        if live is None:
            detector.reset()
        else:
            live.reset_capture()
        room_hits = clip_hits = 0
        for index, frame in enumerate((*room, *clip)):
            in_room = index < len(room)
            room_frames += in_room
            if live is None:
                detector(frame)
                wake = detector.hits == detector.consecutive
            else:
                live.feed(frame)
                wake = live.state == State.LISTENING
            if wake:
                if in_room:
                    room_hits += 1
                else:
                    clip_hits += 1
                if live is not None:
                    # Production leaves the idle wake detector at the first trigger.
                    break
        room_wakes += room_hits
        if positive:
            misses += clip_hits == 0
            blocked += live is not None and room_hits > 0
        else:
            negative_wakes += clip_hits

    return {
        'positive_clips': positives,
        'missed_clips': misses,
        'negative_clips': len(clips) - positives,
        'negative_false_wakes': negative_wakes,
        'room_false_wakes': room_wakes,
        'room_seconds_replayed': round(room_frames * WAKE_FRAME_SAMPLES / WAKE_SAMPLE_RATE, 3),
        'positives_blocked_by_room_wake': blocked,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('model', type=Path)
    parser.add_argument('--room-wav', required=True, type=Path)
    parser.add_argument('--threshold', default=0.5, type=float)
    parser.add_argument('--consecutive', default=2, type=int, choices=range(1, 6))
    parser.add_argument('--seed', default=0, type=int)
    args = parser.parse_args()
    if args.room_wav.resolve().is_relative_to((args.dataset / 'eval').resolve()):
        parser.error('Choose room audio outside the final eval split.')
    try:
        results = compare_context(
            args.dataset / 'calibration',
            args.model,
            args.room_wav,
            threshold=args.threshold,
            consecutive=args.consecutive,
            seed=args.seed,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    report_json(
        {
            'model': args.model.name,
            'threshold': args.threshold,
            'consecutive': args.consecutive,
            'seed': args.seed,
            'results': results,
        }
    )


if __name__ == '__main__':
    main()
