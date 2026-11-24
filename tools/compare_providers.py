"""Compare direct provider latency on a fixed set of harmless prompts."""

import argparse
import json
import math
import os
import statistics
import time

from rover.config import Config
from rover.providers import PROVIDER_ERRORS, LocalLLM, _configured_cloud, speak_stream
from rover.text_normalize import validate_reply

PROMPTS = (
    [('user', 'How are you doing today?')],
    [('user', 'Who was Albert Einstein?')],
    [('user', 'Who was Einstein?'), ('model', 'A physicist.'), ('user', 'When was he born?')],
    [('user', 'Give me one short idea for a study break.')],
)


def statistics_ms(values):
    if not values:
        return None
    ordered = sorted(values)
    return {
        'median_ms': round(statistics.median(ordered), 1),
        'p95_ms': round(ordered[math.ceil(len(ordered) * 0.95) - 1], 1),
    }


def measure(provider, rounds, show_replies):
    first, phrase, complete, outcomes = [], [], [], []
    for _ in range(rounds):
        for prompt_id, history in enumerate(PROMPTS, 1):
            started = time.perf_counter()
            deltas = provider.reply_stream(history)
            try:
                initial = next(deltas)
                first_ms = (time.perf_counter() - started) * 1000
                first_phrase = []

                def speak(_):
                    if not first_phrase:
                        first_phrase.append((time.perf_counter() - started) * 1000)

                def chunks():
                    yield initial
                    yield from deltas

                def interrupted(exc, *, partial):
                    raise exc

                answer = validate_reply(speak_stream(chunks(), speak, on_interrupt=interrupted))
                phrase.extend(first_phrase)
            except (StopIteration, *PROVIDER_ERRORS) as exc:
                status = getattr(exc, 'code', None)
                error = f'HTTP {status}' if status is not None else type(exc).__name__
                outcomes.append({'prompt': prompt_id, 'error': error})
            else:
                first.append(first_ms)
                complete.append((time.perf_counter() - started) * 1000)
                outcomes.append(
                    {'prompt': prompt_id, 'reply': answer}
                    if show_replies
                    else {'prompt': prompt_id, 'received': True}
                )
            finally:
                deltas.close()
    return {
        'attempts': len(outcomes),
        'failure_percent': round(100 * (len(outcomes) - len(first)) / len(outcomes), 1),
        'first_text': statistics_ms(first),
        'first_phrase': statistics_ms(phrase),
        'complete_text': statistics_ms(complete),
        'outcomes': outcomes,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('providers', nargs='+', choices=('gemini', 'groq', 'local'))
    parser.add_argument('--rounds', type=int, choices=range(1, 6), default=1)
    parser.add_argument('--show-replies', action='store_true')
    parser.add_argument('--allow-cloud', action='store_true', help='Authorize live cloud requests.')
    args = parser.parse_args(argv)

    if not args.allow_cloud and any(name != 'local' for name in args.providers):
        parser.error('Cloud benchmarks require --allow-cloud.')
    os.environ.setdefault('ROVER_MODEL', 'gemini-3.1-flash-lite')
    try:
        config = Config.from_env()
        providers = {
            name: LocalLLM(config.local_port, config.local_timeout, config=config)
            if name == 'local'
            else _configured_cloud(name, config, alternate=True)
            for name in dict.fromkeys(args.providers)
        }
    except ValueError as exc:
        parser.error(str(exc))
    results = {
        name: measure(provider, args.rounds, args.show_replies)
        for name, provider in providers.items()
    }
    print(json.dumps(results, indent=2, ensure_ascii=True))


if __name__ == '__main__':
    main()
