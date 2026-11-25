"""Check the selected Rover voice setup without recording or generating a reply."""

import argparse
import importlib
import os
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError

from rover.audio.wake import OpenWake, default_wake_model, model_directory
from rover.config import Config, cloud_services
from rover.providers import PROVIDER_ERRORS, _configured_cloud
from rover.voice_cli import _device
from tools.check_backends import check_model_files
from tools.check_cloud import listed_models
from tools.voice_launcher import CLOUD_KEYS, DEFAULT_VOICE

VOICE_INSTALL = 'python -m pip install -r requirements-voice.txt'
WHISPER_INSTALL = 'python -m pip install -r requirements-whisper.txt'
PIPER_INSTALL = 'python -m pip install -r requirements-piper.txt'


class Report:
    def __init__(self):
        self.ok = True

    def check(self, label, passed, fix):
        self.ok &= passed
        print(f'PASS {label}' if passed else f'FAIL {label}. Fix: {fix}')


def _importable(package):
    try:
        importlib.import_module(package)
    except (ImportError, OSError, RuntimeError):
        return False
    return True


def _writable(path):
    def probe(database):
        with closing(sqlite3.connect(database, timeout=1)) as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute(
                'PRAGMA user_version = ' + str(db.execute('PRAGMA user_version').fetchone()[0])
            )
            db.rollback()

    try:
        if path.exists():
            probe(path)
        else:
            with tempfile.TemporaryDirectory(dir=path.parent) as directory:
                probe(Path(directory) / 'probe.db')
    except (OSError, sqlite3.Error):
        return False
    return True


def _wake(report, model, has_packages):
    stem = Path(model).stem.lower()
    if stem == 'hey_rover':
        label = 'Hey Rover wake model loads'
        fix = 'Follow docs/HEY_ROVER.md and install the accepted ONNX at the selected path.'
    elif stem.startswith('hey_jarvis'):
        label = 'Hey Jarvis test mode loads (explicit selection)'
        fix = 'Run python -m tools.voice_launcher --setup --test-jarvis and retry.'
    else:
        report.check(
            'Wake mode', False, 'Select --wake-model PATH/hey_rover.onnx or --test-jarvis.'
        )
        return
    try:
        if not has_packages:
            raise ImportError
        OpenWake(model)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError):
        report.check(label, False, fix)
    except Exception:
        # Native ONNX and PortAudio extensions expose backend-specific error classes.
        report.check(label, False, fix)
    else:
        report.check(label, True, fix)


def _audio(report, args, has_audio, rate):
    for kind, device, sample_rate in (
        ('input', args.input_device, 16000),
        ('output', args.output_device, rate),
    ):
        label = (
            'Microphone supports Rover capture' if kind == 'input' else 'Speaker supports playback'
        )
        try:
            if not has_audio:
                raise ImportError
            import sounddevice as sd

            check = sd.check_input_settings if kind == 'input' else sd.check_output_settings
            check(device=device, samplerate=sample_rate, channels=1, dtype='int16')
        except Exception:
            report.check(
                label,
                False,
                f'Connect the device, run python voice_cli.py --list-devices, '
                f'and retry with --{kind}-device DEVICE.',
            )
        else:
            report.check(label, True, '')


def _cloud(report, service, config, *, alternate=None):
    variable = CLOUD_KEYS.get(service)
    if variable is None:
        report.check('Cloud provider selection', False, 'Choose groq or gemini.')
        return
    keyed = bool(os.getenv(variable, '').strip())
    name = service.title()
    report.check(f'{name} key is set', keyed, f'Set {variable} privately in your environment.')
    if not keyed:
        return
    model_var = 'ROVER_GROQ_MODEL' if service == 'groq' else 'ROVER_MODEL'
    try:
        provider = _configured_cloud(service, config, alternate=True)
    except ValueError:
        report.check(
            f'{name} provider configuration',
            False,
            f'Set {model_var} to a valid model ID and install requirements-groq.txt for Groq.',
        )
        return
    try:
        models = listed_models(provider)
    except HTTPError as exc:
        fix = (
            f'Check {variable} and its model-list permissions.'
            if exc.code in (401, 403)
            else f'Check {name} service status and model-list access, then retry.'
        )
        report.check(f'{name} model listing (HTTP {exc.code})', False, fix)
        exc.close()
    except PROVIDER_ERRORS:
        report.check(f'{name} is reachable', False, 'Restore internet/DNS access and retry.')
    else:
        report.check(f'{name} is reachable', True, '')
        report.check(
            f'{name} primary model ID is listed',
            provider.model in models,
            f'Set {model_var} to an ID listed by the provider for this account.',
        )
        if alternate:
            report.check(
                'Gemini alternate model ID is listed',
                alternate in models,
                'Set ROVER_GEMINI_SECONDARY_MODEL to a listed Gemini ID or unset it.',
            )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    root = model_directory()
    stt = parser.add_mutually_exclusive_group()
    stt.add_argument('--whisper-model', type=Path)
    stt.add_argument('--vosk-model', type=Path)
    tts = parser.add_mutually_exclusive_group()
    tts.add_argument('--piper-model', type=Path)
    tts.add_argument('--espeak', metavar='EXECUTABLE')
    wake = parser.add_mutually_exclusive_group()
    wake.add_argument('--wake-model')
    wake.add_argument('--test-jarvis', action='store_true')
    parser.add_argument('--input-device', type=_device)
    parser.add_argument('--output-device', type=_device)
    parser.add_argument('--db', type=Path)
    parser.add_argument('--silero', action='store_true')
    parser.add_argument('--online', action='store_true')
    parser.add_argument('--cloud', choices=CLOUD_KEYS)
    parser.add_argument('--backup-cloud', choices=CLOUD_KEYS)
    args = parser.parse_args(argv)

    report = Report()
    report.check(
        f'Python {sys.version_info.major}.{sys.version_info.minor} supports Rover',
        sys.version_info[:2] >= (3, 11),
        'Install Python 3.11 and recreate the voice environment with install.py.',
    )
    try:
        config = Config.from_env()
    except ValueError:
        report.check(
            'Rover configuration', False, 'Restore valid ROVER_* settings in rover/config.py.'
        )
        return 1
    audio_fix = VOICE_INSTALL
    if sys.platform.startswith('linux'):
        audio_fix = (
            'On Raspberry Pi OS or Ubuntu run sudo apt install libportaudio2, then ' + VOICE_INSTALL
        )
    packages = [
        ('sounddevice', audio_fix),
        ('openwakeword', VOICE_INSTALL),
        ('numpy', VOICE_INSTALL),
    ]
    vad = (
        [('silero_vad', 'python -m pip install -r requirements-desktop-vad.txt')]
        if args.silero
        else []
    )
    stt = 'vosk' if args.vosk_model else 'whisper'
    packages += vad + [
        ('vosk', 'python -m pip install -r requirements-vosk.txt')
        if args.vosk_model
        else ('faster_whisper', WHISPER_INSTALL)
    ]
    if not args.espeak:
        packages.append(('piper', PIPER_INSTALL))
    installed = {}
    for name, fix in packages:
        installed[name] = _importable(name)
        report.check(f'{name} package loads', installed[name], fix)
    path = args.vosk_model or args.whisper_model or root / 'whisper-tiny.en'
    report.check(
        f'{stt.title()} model files are present',
        check_model_files(stt, path),
        'Install a Vosk model directory and select --vosk-model DIR.'
        if args.vosk_model
        else 'Run python -m tools.voice_launcher --setup --test-jarvis.',
    )
    if args.espeak:
        report.check(
            'eSpeak executable is present',
            shutil.which(args.espeak) is not None,
            'Install eSpeak, then pass its executable path with --espeak.',
        )
        rate = 22050
    else:
        piper = args.piper_model or root / 'piper' / f'{DEFAULT_VOICE}.onnx'
        report.check(
            'Piper model and sidecar are present',
            check_model_files('piper', piper),
            'Run python -m tools.voice_launcher --install-voice or select --piper-model FILE.',
        )
        rate = _piper_rate(piper)
    _wake(
        report,
        'hey_jarvis' if args.test_jarvis else args.wake_model or default_wake_model(),
        installed['openwakeword'] and installed['numpy'],
    )
    _audio(report, args, installed['sounddevice'], rate)
    report.check(
        'Database is writable',
        _writable(args.db or Path(config.db_path)),
        'Create its parent directory, grant your user write access, or choose --db FILE.',
    )
    if args.online:
        primary, backup = cloud_services()
        primary, backup = args.cloud or primary, args.backup_cloud or backup
        if primary == backup:
            report.check(
                'Cloud provider selection', False, 'Select different primary and backup providers.'
            )
        else:
            _cloud(
                report,
                primary,
                config,
                alternate=(
                    os.getenv('ROVER_GEMINI_SECONDARY_MODEL')
                    if primary == 'gemini' and not backup
                    else None
                ),
            )
            if backup:
                _cloud(report, backup, config)
    else:
        report.check('Offline mode needs no cloud keys', True, '')
    return int(not report.ok)


def _piper_rate(path):
    import json

    try:
        data = json.loads(path.with_suffix(path.suffix + '.json').read_text(encoding='utf-8'))
        return int(data['audio']['sample_rate'])
    except (OSError, ValueError, TypeError, KeyError):
        return 22050
