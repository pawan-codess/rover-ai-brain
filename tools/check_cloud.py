"""Test each configured cloud directly without routing to fallbacks or sending memories."""

import argparse
import os
import time

from rover.config import Config
from rover.providers import PROVIDER_ERRORS, ChatCloud, _configured_cloud, cloud_error_message

PROMPT = [('user', 'Reply with just the word OK.')]


def listed_models(provider):
    """Query the provider directly without sending a conversation."""
    return set(provider.available_models())


def check(provider, name, *, complete):
    if isinstance(provider, ChatCloud):
        try:
            models = listed_models(provider)
        except PROVIDER_ERRORS as exc:
            print(f'[CHECK] Groq model listing failed: {cloud_error_message(exc)}')
            return False
        print(f'[CHECK] Groq authentication and listing: OK ({len(models)} models)')
        candidates = ('openai/gpt-oss-20b', 'qwen/qwen3.8-27b', 'openai/gpt-oss-120b')
        print(
            '[CHECK] Listed comparison models: '
            + (
                ', '.join(m for m in candidates if m in models)
                or 'none of the suggested candidates'
            )
        )
        if provider.model not in models:
            print(f'[CHECK] {provider.model} is absent for this key. Select an allowed model.')
            return False
        print(
            f'[CHECK] Model listed: {provider.model}. Testing completion checks generation access.'
        )
    if not complete:
        print(f'[CHECK] {name}: completion skipped.')
        return True
    started = time.monotonic()
    stream = provider.reply_stream(PROMPT)
    try:
        first = next(stream)
        first_ms = (time.monotonic() - started) * 1000
        answer = first + ''.join(stream)
        if not answer.strip():
            raise ValueError('Empty response.')
    except StopIteration:
        print(f'[CHECK] {name} ({provider.model}) returned no text.')
        return False
    except PROVIDER_ERRORS as exc:
        print(f'[CHECK] {name} ({provider.model}) failed: {cloud_error_message(exc)}')
        return False
    finally:
        stream.close()
    total = (time.monotonic() - started) * 1000
    print(
        f'[CHECK] {name} ({provider.model}) completion: OK; first text {first_ms:.0f} ms, '
        f'total {total:.0f} ms.'
    )
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('providers', nargs='+', choices=('groq', 'gemini'))
    parser.add_argument('--allow-completion', action='store_true')
    args = parser.parse_args(argv)
    complete = args.allow_completion
    if not complete:
        complete = input('Send one short streaming completion per provider (may use quota)? [y/N] ')
        complete = complete.strip().lower() in ('y', 'yes')
    os.environ.setdefault('ROVER_MODEL', 'gemini-3.1-flash-lite')
    try:
        config = Config.from_env()
        providers = [
            (name, _configured_cloud(name, config, alternate=True))
            for name in dict.fromkeys(args.providers)
        ]
    except ValueError as exc:
        parser.error(str(exc))
    outcomes = [check(provider, name, complete=complete) for name, provider in providers]
    return 0 if complete and all(outcomes) else 1


if __name__ == '__main__':
    raise SystemExit(main())
