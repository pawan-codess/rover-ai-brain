"""Record consented wake-word and background clips locally from a microphone."""

import argparse
import uuid
import wave
from pathlib import Path


def record(path, seconds, device):
    import sounddevice as sd

    remaining = round(16000 * seconds)
    with (
        sd.RawInputStream(samplerate=16000, channels=1, dtype='int16', device=device) as stream,
        path.open('xb') as output,
        wave.open(output, 'wb') as wav,
    ):
        wav.setparams((1, 2, 16000, 0, 'NONE', ''))
        while remaining:
            frames = min(remaining, 1280)
            pcm, overflow = stream.read(frames)
            if overflow:
                raise RuntimeError('Audio overflow. Discarded this clip.')
            wav.writeframesraw(pcm)
            remaining -= frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('split', choices=('train', 'calibration', 'eval'))
    parser.add_argument('kind', choices=('positive', 'negative'))
    parser.add_argument('--count', type=int, default=1)
    parser.add_argument('--seconds', type=float, default=2.0)
    parser.add_argument('--device', type=int)
    args = parser.parse_args()
    if not (1 <= args.count <= 100 and 0.2 <= args.seconds <= 30):
        parser.error('Use 1–100 clips of 0.2–30 seconds.')
    consent = input('Record locally with permission from all speakers present? [y/N] ')
    if consent.strip().lower() not in ('y', 'yes'):
        return
    directory = args.dataset / args.split / args.kind
    directory.mkdir(parents=True, exist_ok=True)
    print(
        'Say Hey Rover.' if args.kind == 'positive' else 'Record speech or noise without Hey Rover.'
    )
    for index in range(args.count):
        input(f'Clip {index + 1}/{args.count}. Press Enter when ready, or Ctrl+C to stop: ')
        path = directory / f'{uuid.uuid4().hex}.wav'
        print('Recording...', flush=True)
        try:
            record(path, args.seconds, args.device)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        print(f'Saved {path}', flush=True)


if __name__ == '__main__':
    main()
