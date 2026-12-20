"""Explicit, cross-platform virtual environment installer."""

import argparse
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKIPPED = 'tflite-runtime'  # openWakeWord lists it, but ROVER runs wake models with ONNX.


def unexpected_problems(pip_check_output: str) -> list[str]:
    """Return pip check lines other than the deliberately skipped TFLite runtime."""
    return [
        line
        for line in pip_check_output.splitlines()
        if line.strip() and SKIPPED not in line and not line.startswith('No broken')
    ]


def _options() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument('--voice', action='store_true')
    parser.add_argument(
        '--neural',
        action='store_true',
        help='Compatibility desktop profile: voice, Piper and Silero.',
    )
    parser.add_argument('--whisper', action='store_true')
    parser.add_argument('--piper', action='store_true')
    parser.add_argument('--desktop-vad', action='store_true')
    parser.add_argument('--wake-assets', action='store_true')
    args = parser.parse_args()
    if args.wake_assets and not (args.voice or args.neural):
        parser.error('--wake-assets requires --voice or --neural')
    if sys.version_info < (3, 11):
        parser.error('Python 3.11 or newer is required')
    return args


def main() -> None:
    args = _options()
    env = ROOT / '.venv'
    venv.EnvBuilder(with_pip=True).create(env)
    python = env / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')

    def run(*command):
        subprocess.run([str(python), *command], cwd=ROOT, check=True)

    run('-m', 'pip', 'install', 'pytest')
    if args.voice or args.neural:
        run('-m', 'pip', 'install', '-r', 'requirements-voice.txt')
        run('-m', 'pip', 'install', '--no-deps', '-r', 'requirements-wake.txt')
    for enabled, profile in (
        (args.whisper, 'whisper'),
        (args.piper or args.neural, 'piper'),
        (args.desktop_vad or args.neural, 'desktop-vad'),
    ):
        if enabled:
            run('-m', 'pip', 'install', '-r', f'requirements-{profile}.txt')
    if args.wake_assets:
        run('-c', 'from openwakeword.utils import download_models; download_models()')
    check = subprocess.run(
        [str(python), '-m', 'pip', 'check'], cwd=ROOT, capture_output=True, text=True
    )
    problems = unexpected_problems(check.stdout + check.stderr)
    if problems:
        raise SystemExit('\n'.join(problems))
    run('-m', 'pytest', '-q')
    print('Installation and core tests completed.')
    print(f'Launch reviewer demo: "{python}" demo.py')
    print('Voice models and operating-system audio libraries may still be required.')


if __name__ == '__main__':
    main()
