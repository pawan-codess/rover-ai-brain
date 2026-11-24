import argparse

from rover import Brain, Memory
from rover.config import Config
from rover.providers import add_provider_options, configured_provider
from rover.runtime import text_loop


def main():
    parser = argparse.ArgumentParser()
    try:
        config = Config.from_env()
    except ValueError as exc:
        parser.error(str(exc))
    parser.add_argument('--db', default=config.db_path)
    add_provider_options(parser, config.local_port)
    args = parser.parse_args()
    provider = configured_provider(parser, args, config)
    memory = Memory(args.db)
    brain = Brain(memory, provider, config=config)
    try:
        text_loop(brain)
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        memory.close()
