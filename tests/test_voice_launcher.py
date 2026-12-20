import os
from pathlib import Path

import pytest

from tools import voice_launcher
from tools.__main__ import main as diagnostics


@pytest.fixture
def launcher(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(voice_launcher, 'model_directory', lambda: tmp_path)
    monkeypatch.setattr(
        voice_launcher, '_run', lambda *args, env=None: calls.append((args, env)) or 0
    )
    for key in ('GROQ_API_KEY', 'GEMINI_API_KEY', 'ROVER_CLOUD_PROVIDER', 'ROVER_CLOUD_SECONDARY'):
        monkeypatch.delenv(key, raising=False)
    return calls


def test_offline_defaults_and_device_arguments(launcher):
    assert voice_launcher.main(['--test-jarvis', '--input-device', 'USB microphone']) == 0
    ((args, env),) = launcher
    assert args[0] == 'voice_cli.py'
    assert Path(args[2]).name == 'whisper-tiny.en'
    assert Path(args[4]).name == 'en_US-ryan-medium.onnx'
    assert args[5:] == ('--wake-model', 'hey_jarvis', '--input-device', 'USB microphone')
    assert env is None


def test_cloud_preflight_uses_child_environment(launcher, monkeypatch):
    monkeypatch.setattr(voice_launcher.getpass, 'getpass', lambda _prompt: 'example-key')
    assert (
        voice_launcher.main(
            [
                '--online',
                '--cloud',
                'groq',
                '--backup-cloud',
                'gemini',
                '--groq-model',
                'openai/gpt-oss-120b',
                '--preflight',
                '--wake-model',
                'my wake.onnx',
            ]
        )
        == 0
    )
    (check, env), (voice, voice_env) = launcher
    assert check == ('-m', 'tools', 'check-cloud', 'groq', 'gemini')
    assert voice[-3:] == ('--online', '--wake-model', 'my wake.onnx')
    assert voice_env is env
    assert env['ROVER_GROQ_MODEL'] == 'openai/gpt-oss-120b'
    assert env['GROQ_API_KEY'] == env['GEMINI_API_KEY'] == 'example-key'
    assert 'GROQ_API_KEY' not in os.environ


def test_failed_preflight_blocks_voice(launcher, monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY', 'example-key')
    monkeypatch.setattr(voice_launcher, '_run', lambda *args, env=None: launcher.append(args) or 1)
    assert voice_launcher.main(['--online', '--cloud', 'groq', '--preflight']) == 1
    assert launcher == [('-m', 'tools', 'check-cloud', 'groq')]


def test_invalid_arguments_fail_before_prompt(launcher):
    with pytest.raises(SystemExit) as exc:
        voice_launcher.main(['--online', '--endpoint-ms', '801'])
    assert exc.value.code == 2
    assert not launcher


def test_diagnostics_help_forwards_arguments(capsys):
    with pytest.raises(SystemExit) as exc:
        diagnostics(['check-models', '--help'])
    assert exc.value.code == 0
    assert '--wake-wav' in capsys.readouterr().out


def test_setup_installs_wake_package_without_its_tflite_dependency(launcher, monkeypatch, tmp_path):
    results = iter((0, 1))
    monkeypatch.setattr(
        voice_launcher, '_run', lambda *args, env=None: launcher.append(args) or next(results)
    )
    args = voice_launcher._parser().parse_args(['--setup', '--test-jarvis'])
    assert voice_launcher._prepare(args, tmp_path) == 1
    voice, wake = launcher
    assert 'requirements-voice.txt' in voice
    assert wake == ('-m', 'pip', 'install', '--no-deps', '-r', 'requirements-wake.txt')
