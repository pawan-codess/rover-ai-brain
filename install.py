"""Explicit, cross-platform virtual environment installer."""
import argparse
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--voice', action='store_true')
    parser.add_argument('--neural', action='store_true')
    parser.add_argument('--wake-assets', action='store_true')
    args = parser.parse_args()
    if args.wake_assets and not (args.voice or args.neural):
        parser.error('--wake-assets requires --voice or --neural')
    if sys.version_info < (3, 11):
        parser.error('Python 3.11+ required; 3.11 recommended for audio wheels')
    env = ROOT / '.venv'
    venv.EnvBuilder(with_pip=True).create(env)
    python = env / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
    def run(*command):
        subprocess.run([str(python), *command], cwd=ROOT, check=True)
    run('-m', 'pip', 'install', 'pytest')
    if args.voice or args.neural:
        run('-m', 'pip', 'install', '-r', 'requirements-voice.txt')
    if args.neural:
        run('-m', 'pip', 'install', '-r', 'requirements-neural.txt')
    if args.wake_assets:
        run('-c', 'from openwakeword.utils import download_models; download_models()')
    run('-m', 'pip', 'check')
    run('-m', 'pytest', '-q')
    print('Installation and core tests completed.')
    print(f'Launch reviewer demo: "{python}" demo.py')
    print('Voice models and operating-system audio libraries may still be required.')


if __name__ == '__main__':
    main()
