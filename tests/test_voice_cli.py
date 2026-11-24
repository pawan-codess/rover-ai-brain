import sys
from types import SimpleNamespace

from rover.voice_cli import _device, _select_devices, main


def test_audio_device_listing_needs_no_model(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['voice_cli.py', '--list-devices'])
    monkeypatch.setitem(sys.modules, 'sounddevice', SimpleNamespace(query_devices=lambda: 'Mic'))
    assert main() == 0
    assert capsys.readouterr().out == 'Mic\n'


def test_audio_device_choices_apply_to_playback_and_capture(monkeypatch):
    calls = []
    audio = SimpleNamespace(
        default=SimpleNamespace(),
        query_devices=lambda device, kind: calls.append((device, kind)),
    )
    monkeypatch.setitem(sys.modules, 'sounddevice', audio)
    args = SimpleNamespace(input_device=_device('2'), output_device=_device('Speakers'))
    args.list_devices = False
    assert not _select_devices(args)
    assert calls == [(2, 'input'), ('Speakers', 'output')]
    assert audio.default.device == (2, 'Speakers')
