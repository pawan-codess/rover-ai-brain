"""Discover Rover diagnostic and benchmark commands."""

import argparse
import importlib

COMMANDS = {
    'doctor': 'doctor',
    'check-models': 'check_backends',
    'check-cloud': 'check_cloud',
    'compare-providers': 'compare_providers',
    'compare-whisper': 'compare_whisper',
    'benchmark': 'benchmark',
    'profile': 'pi_profile',
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=COMMANDS)
    parser.add_argument('options', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = importlib.import_module(f'tools.{COMMANDS[args.command]}')
    return command.main(args.options)


if __name__ == '__main__':
    raise SystemExit(main())
