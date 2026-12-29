"""Shared launcher for the standard Whisper, Piper and openWakeWord profile."""

import argparse
import getpass
import os
import subprocess
import sys
import warnings

from rover.audio.wake import model_directory
from rover.config import Config, cloud_services
from rover.voice_cli import _parser as voice_parser

CLOUD_KEYS = {'groq': 'GROQ_API_KEY', 'gemini': 'GEMINI_API_KEY'}
DEFAULT_VOICE = 'en_US-ryan-medium'
VOICES = (DEFAULT_VOICE, 'en_US-ryan-low', 'en_GB-alan-low', 'en_US-ljspeech-medium')


def _parser():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog='Extra voice options are accepted. Run with --voice-help to see them.',
        allow_abbrev=False,
    )
    mode = parser.add_mutually_exclusive_group()
    for flag, help_text in (
        ('inspect', 'List Python and audio devices.'),
        ('setup', 'Install voice dependencies and download the selected assets.'),
        ('install-voice', 'Install Piper and download the selected voice.'),
        ('sample-voice', 'Synthesize a local voice sample WAV.'),
        ('check-cloud', 'Run provider connectivity and optional generation checks.'),
        ('benchmark-cloud', 'Compare selected cloud providers with fixed prompts.'),
        ('voice-help', 'Show advanced voice runtime options.'),
    ):
        mode.add_argument(f'--{flag}', action='store_true', help=help_text)
    parser.add_argument('--online', action='store_true', help='Enable opt-in cloud inference.')
    parser.add_argument('--cloud', choices=(*CLOUD_KEYS, 'local'), help='Primary model provider.')
    parser.add_argument('--backup-cloud', choices=CLOUD_KEYS, help='Backup cloud provider.')
    parser.add_argument('--groq-model', help='Override ROVER_GROQ_MODEL for this invocation.')
    parser.add_argument('--gemini-model', help='Override ROVER_MODEL for this invocation.')
    parser.add_argument(
        '--preflight', action='store_true', help='Require cloud checks before voice.'
    )
    parser.add_argument('--test-jarvis', action='store_true', help='Use Hey Jarvis for testing.')
    parser.add_argument('--voice', choices=VOICES)
    parser.add_argument('--whisper-profile', choices=('tiny.en', 'base.en'), default='tiny.en')
    return parser


def _run(*args, env=None):
    return subprocess.run([sys.executable, *args], env=env, check=False).returncode


def _prepare(args, model_root):
    voice = args.voice or DEFAULT_VOICE
    voices = model_root / 'piper'
    voices.mkdir(parents=True, exist_ok=True)
    if args.setup:
        status = _run(
            '-m',
            'pip',
            'install',
            '-r',
            'requirements-voice.txt',
            '-r',
            'requirements-whisper.txt',
            '-r',
            'requirements-piper.txt',
        )
        if status:
            return status
        status = _run('-m', 'pip', 'install', '--no-deps', '-r', 'requirements-wake.txt')
        if status:
            return status
        from faster_whisper.utils import download_model
        from openwakeword.utils import download_models

        wake = 'hey_jarvis' if args.test_jarvis else 'hey_rover'
        download_models([wake])
        download_model(
            args.whisper_profile, output_dir=str(model_root / f'whisper-{args.whisper_profile}')
        )
    else:
        status = _run('-m', 'pip', 'install', '-r', 'requirements-piper.txt')
        if status:
            return status
    return _run('-m', 'piper.download_voices', '--download-dir', str(voices), voice)


def _cloud_environment(parser, args):
    env = os.environ.copy()
    for key, value in (
        ('ROVER_CLOUD_PROVIDER', args.cloud or ('groq' if args.check_cloud else None)),
        ('ROVER_CLOUD_SECONDARY', args.backup_cloud),
        ('ROVER_GROQ_MODEL', args.groq_model),
        ('ROVER_MODEL', args.gemini_model),
    ):
        if value is not None:
            env[key] = value
    env.setdefault('ROVER_MODEL', 'gemini-3.1-flash-lite')
    primary, backup = cloud_services(env)
    known = (*CLOUD_KEYS, 'local')
    if primary not in known or (backup and backup not in known):
        parser.error('Providers must be gemini, groq or local.')
    if primary == backup:
        parser.error('Choose a different secondary cloud provider.')
    services = [primary, backup] if backup else [primary]
    for service in services:
        if service == 'local':
            continue
        variable = CLOUD_KEYS[service]
        if env.get(variable, '').strip():
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error', getpass.GetPassWarning)
                secret = getpass.getpass(f'{service} API key (hidden, session only): ').strip()
        except (EOFError, getpass.GetPassWarning):
            secret = ''
        if not secret and (args.check_cloud or args.preflight or args.benchmark_cloud):
            parser.error(f'{variable} is required for the requested cloud check.')
        if secret:
            env[variable] = secret
    return env, services


def main(argv=None):
    parser = _parser()
    args, extra = parser.parse_known_args(argv)
    try:
        config = Config.from_env()
        if args.voice_help:
            return _run('voice_cli.py', '--help')
        online = args.online or args.check_cloud
        if (args.preflight or args.benchmark_cloud) and not online:
            parser.error('--preflight and --benchmark-cloud require --online.')
        model_root = model_directory()
        voice = args.voice or DEFAULT_VOICE
        voice_path = model_root / 'piper' / f'{voice}.onnx'
        if args.inspect:
            if extra:
                parser.error('Use advanced voice arguments in a voice run.')
            print(sys.version, flush=True)
            return _run('voice_cli.py', '--list-devices')
        if args.setup or args.install_voice or args.sample_voice:
            if extra:
                parser.error('Use advanced voice arguments in a voice run.')
            if not args.sample_voice:
                return _prepare(args, model_root)
            from rover.audio.tts import PiperTTS

            sample = model_root / f'{voice}-sample.wav'
            sample.write_bytes(
                PiperTTS(voice_path).synthesize("Hey! Good to see you again. How's your day going?")
            )
            print(sample)
            return 0
        if args.voice is None and not voice_path.is_file():
            existing = voice_path.with_name('en_US-ljspeech-medium.onnx')
            if existing.is_file():
                voice_path = existing
        voice_args = [
            '--whisper-model',
            str(model_root / f'whisper-{args.whisper_profile}'),
            '--piper-model',
            str(voice_path),
        ]
        if args.test_jarvis:
            voice_args.extend(('--wake-model', 'hey_jarvis'))
        if online:
            voice_args.append('--online')
        if set(extra) & {'--online', '--list-devices'}:
            parser.error('Use launcher options --online or --inspect.')
        runtime_parser = voice_parser(config)
        runtime_parser.allow_abbrev = False
        runtime_parser.parse_args([*voice_args, *extra])
        env = None
        if online:
            env, services = _cloud_environment(parser, args)
            if args.check_cloud or args.preflight:
                status = _run('-m', 'tools', 'check-cloud', *services, env=env)
                if args.check_cloud or status:
                    return status
            if args.benchmark_cloud:
                return _run(
                    '-m',
                    'tools',
                    'compare-providers',
                    *services,
                    '--allow-cloud',
                    '--rounds',
                    '2',
                    '--show-replies',
                    env=env,
                )
        return _run('voice_cli.py', *voice_args, *extra, env=env)
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f'ROVER launcher stopped: {exc}\n')
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
