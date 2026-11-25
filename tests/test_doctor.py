import io
import json
from types import SimpleNamespace
from urllib.error import URLError

from rover.providers import Gemini
from tools.doctor import main


def test_mock_offline_profile_needs_no_cloud_key(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr('tools.doctor._importable', lambda _: True)
    monkeypatch.setattr('tools.doctor.check_model_files', lambda *_: True)
    monkeypatch.setattr('tools.doctor.OpenWake', lambda name: name == 'hey_jarvis')
    import sys

    monkeypatch.setitem(
        sys.modules,
        'sounddevice',
        SimpleNamespace(
            check_input_settings=lambda **_: None, check_output_settings=lambda **_: None
        ),
    )
    monkeypatch.delenv('GROQ_API_KEY', raising=False)
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    db = tmp_path / 'rover.db'
    assert main(['--test-jarvis', '--db', str(db)]) == 0
    assert not db.exists()
    assert 'PASS Offline mode needs no cloud keys' in capsys.readouterr().out


def test_mock_doctor_distinguishes_missing_key_model_and_network(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr('tools.doctor.sys.platform', 'linux')
    monkeypatch.setattr('tools.doctor._importable', lambda _: False)
    monkeypatch.setattr('tools.doctor.check_model_files', lambda *_: False)
    monkeypatch.setenv('GROQ_API_KEY', 'secret-groq-value')
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    monkeypatch.setattr(
        'tools.doctor._configured_cloud', lambda *_, **__: SimpleNamespace(model='selected')
    )
    monkeypatch.setattr('tools.doctor.listed_models', lambda _: {'other'})
    flags = [
        '--online',
        '--cloud',
        'groq',
        '--backup-cloud',
        'gemini',
        '--db',
        str(tmp_path / 'db'),
    ]
    assert main(flags) == 1
    output = capsys.readouterr().out
    assert 'sudo apt install libportaudio2' in output
    assert 'PASS Groq is reachable' in output
    assert 'FAIL Groq primary model ID is listed' in output
    assert 'FAIL Gemini key is set' in output
    assert 'secret-groq-value' not in output

    def offline(_):
        raise URLError('secret-groq-value')

    monkeypatch.setattr('tools.doctor.listed_models', offline)
    assert main(flags) == 1
    output = capsys.readouterr().out
    assert 'FAIL Groq is reachable' in output
    assert 'secret-groq-value' not in output


def test_mock_gemini_model_listing_paginates_without_transcripts(monkeypatch):
    def open_page(request, timeout):
        assert request.data is None
        assert request.get_header('X-goog-api-key') == 'mock'
        assert 'mock' not in request.full_url
        page = {'models': [{'name': 'models/model-b'}]}
        if 'pageToken=' not in request.full_url:
            page = {'models': [{'name': 'models/model-a'}], 'nextPageToken': 'next'}
        return io.BytesIO(json.dumps(page).encode())

    monkeypatch.setattr('urllib.request.urlopen', open_page)
    assert Gemini('mock', 'model-a').available_models() == ['model-a', 'model-b']
