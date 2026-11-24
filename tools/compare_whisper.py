"""Compare installed Whisper models using the same local labeled WAV clips."""

import argparse
import json
import re
import statistics
import time
from pathlib import Path

from rover.audio.stt import WhisperSTT, load_vocabulary
from tools.metrics import elapsed_ms, read_pcm


def words(text):
    return re.findall(r"[\w]+(?:['’][\w]+)?", text.casefold().replace('’', "'"))


def word_errors(reference, guess):
    previous = list(range(len(guess) + 1))
    for number, expected in enumerate(reference, 1):
        current = [number]
        for index, actual in enumerate(guess, 1):
            current.append(
                min(
                    previous[index] + 1,
                    current[-1] + 1,
                    previous[index - 1] + (actual != expected),
                )
            )
        previous = current
    return previous[-1]


def compare(model, samples, threads, **hints):
    started = time.perf_counter()
    recognizer = WhisperSTT(model, threads, **hints)
    cold = elapsed_ms(started)
    times = []
    errors = references = empty = 0
    for pcm, reference in samples:
        started = time.perf_counter()
        text = recognizer.transcribe(pcm)
        times.append(elapsed_ms(started))
        recognized = words(text)
        errors += word_errors(reference, recognized)
        references += len(reference)
        empty += not recognized
    return {
        'initialization_ms': round(cold, 1),
        'median_transcription_ms': round(statistics.median(times), 1),
        'word_error_percent': round(100 * errors / references, 1),
        'empty_transcripts': empty,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path, help='JSON list of {"wav": "...", "text": "..."}.')
    parser.add_argument('models', nargs='+', type=Path)
    parser.add_argument('--vocabulary-file', type=Path)
    parser.add_argument('--hint-mode', choices=('hotwords', 'initial_prompt'), default='hotwords')
    parser.add_argument('--threads', type=int, default=2)
    args = parser.parse_args(argv)
    samples = [
        (read_pcm(args.manifest.parent / item['wav'], bounded=True), words(item['text']))
        for item in json.loads(args.manifest.read_text(encoding='utf-8'))
    ]
    if not samples or not all(reference for _, reference in samples):
        parser.error('Include at least one clip and nonempty reference text for every clip.')
    hints = (
        dict(vocabulary=load_vocabulary(args.vocabulary_file), hint_mode=args.hint_mode)
        if args.vocabulary_file
        else {}
    )
    print(
        json.dumps(
            {str(path): compare(path, samples, args.threads, **hints) for path in args.models},
            indent=2,
        )
    )


if __name__ == '__main__':
    main()
