import io
import json
from urllib.error import HTTPError

import pytest

from rover.config import Config
from rover.providers import ChatCloud, cloud_error_message
from tools.check_cloud import check


def test_listing_and_streaming_are_distinct_checks(monkeypatch, capsys):
    groq = pytest.importorskip('groq')
    httpx = pytest.importorskip('httpx')
    original = groq.Groq
    calls = []

    def request(req):
        assert req.headers['Authorization'] == 'Bearer gsk_testsecret'
        calls.append(str(req.url))
        if req.url.path.endswith('/models'):
            return httpx.Response(200, json={'data': [{'id': 'qwen/qwen3.8-27b'}]})
        assert json.loads(req.content)['reasoning_effort'] == 'none'
        return httpx.Response(
            403,
            json={
                'error': {
                    'type': 'permissions_error',
                    'code': 'model_permission_blocked_project',
                    'message': 'Key gsk_testsecret cannot generate on this project.',
                }
            },
        )

    monkeypatch.setattr(
        groq,
        'Groq',
        lambda **kwargs: original(
            **kwargs,
            http_client=httpx.Client(transport=httpx.MockTransport(request)),
        ),
    )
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


def test_sdk_html_cloudflare_body_preserves_code_and_redacts_key(monkeypatch, capsys):
    groq = pytest.importorskip('groq')
    httpx = pytest.importorskip('httpx')
    original = groq.Groq

    def request(_):
        return httpx.Response(
            403,
            headers={'Content-Type': 'text/html'},
            text='<title>Access denied</title><h1>error code: 1010</h1>'
            '<p>opaque-secret</p><script>private-script</script>',
        )

    monkeypatch.setattr(
        groq,
        'Groq',
        lambda **kwargs: original(
            **kwargs,
            http_client=httpx.Client(transport=httpx.MockTransport(request)),
        ),
    )
    provider = ChatCloud('opaque-secret', 'openai/gpt-oss-120b', Config())
    assert not check(provider, 'groq', complete=True)
    report = capsys.readouterr().out
    assert 'Cloudflare error 1010' in report
    assert 'model listing failed' in report
    assert 'opaque-secret' not in report and 'private-script' not in report


def test_sdk_timeout_preserves_gemini_fallback(monkeypatch):
    from rover.providers import FallbackProvider

    groq = pytest.importorskip('groq')
    httpx = pytest.importorskip('httpx')
    original = groq.Groq
    attempted = []

    def request(req):
        attempted.append(req.url.path)
        assert 0 < req.extensions['timeout']['read'] <= Config().cloud_timeout
        raise httpx.ReadTimeout('simulated clock timeout', request=req)

    monkeypatch.setattr(
        groq,
        'Groq',
        lambda **kwargs: original(
            **kwargs, http_client=httpx.Client(transport=httpx.MockTransport(request))
        ),
    )

    class GeminiBackup:
        def reply(self, history):
            assert history[-1] == ('user', 'Original question')
            return 'Backup answered.'

    provider = FallbackProvider(
        ChatCloud('gsk_testsecret', 'openai/gpt-oss-120b', Config()),
        secondary=GeminiBackup(),
    )
    assert (
        provider.cloud_reply([('user', 'Original question')], lambda _: None) == 'Backup answered.'
    )
    assert attempted == ['/openai/v1/chat/completions']
    assert provider.failures == 1
    assert provider.retry_at > provider.clock()
