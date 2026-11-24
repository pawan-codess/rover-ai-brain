import io
import json
from urllib.error import HTTPError

from rover.config import Config
from rover.providers import ChatCloud, cloud_error_message
from tools.check_cloud import check


def test_listing_and_streaming_are_distinct_checks(monkeypatch, capsys):
    calls = []

    def request(req, timeout):
        assert req.get_header('Authorization') == 'Bearer gsk_testsecret'
        calls.append(req.full_url)
        if req.full_url.endswith('/models'):
            return io.BytesIO(b'{"data":[{"id":"qwen/qwen3.8-27b"}]}')
        assert json.loads(req.data)['reasoning_effort'] == 'none'
        raise HTTPError(
            req.full_url,
            403,
            'Forbidden',
            {},
            io.BytesIO(
                b'{"error":{"type":"permissions_error","code":"model_permission_blocked_project",'
                b'"message":"Key gsk_testsecret cannot generate on this project."}}'
            ),
        )

    monkeypatch.setattr('urllib.request.urlopen', request)
    provider = ChatCloud('gsk_testsecret', 'qwen/qwen3.8-27b', Config())
    assert check(provider, 'groq', complete=False)
    assert len(calls) == 1
    assert not check(provider, 'groq', complete=True)
    report = capsys.readouterr().out
    assert len(calls) == 3
    assert 'model_permission_blocked_project' in report
    assert 'settings/project/limits' in report
    assert 'gsk_testsecret' not in report


def test_http_error_redacts_key_and_limits_output(monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY', 'opaque-value')
    payload = json.dumps({'error': {'message': 'opaque-value\n' + 'x' * 1000}}).encode()
    error = HTTPError('https://api.groq.com', 429, 'Quota', {}, io.BytesIO(payload))
    message = cloud_error_message(error)
    assert 'HTTP 429' in message and 'quota' in message
    assert 'opaque-value' not in message and '\n' not in message
    assert len(message) < 450
