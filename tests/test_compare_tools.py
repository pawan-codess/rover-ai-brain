import pytest

from tools.compare_providers import measure, statistics_ms
from tools.compare_whisper import word_errors, words


def test_word_error_count():
    assert word_errors(words("Hey Rover, it's four"), words("Hey Rova it's full clock")) == 3


def test_mock_provider_comparison_reports_failures_and_successes():
    class Provider:
        calls = 0

        def reply_stream(self, history):
            self.calls += 1
            if self.calls == 1:
                raise TimeoutError()
            yield 'A reply.'

    stats = measure(Provider(), 1, False)
    assert stats['failure_percent'] == 25
    assert stats['first_text']['p95_ms'] >= stats['first_text']['median_ms']
    assert stats['outcomes'][0]['error'] == 'TimeoutError'
    assert statistics_ms([]) is None


@pytest.mark.parametrize('reference, guess, expected', [([], ['a'], 1), (['a'], [], 1)])
def test_word_errors_handles_empty_input(reference, guess, expected):
    assert word_errors(reference, guess) == expected


def test_local_vocabulary_file_accepts_windows_bom(tmp_path):
    from rover.audio.stt import load_vocabulary

    path = tmp_path / 'vocabulary.txt'
    path.write_bytes('# local only\r\nPawan Dahal\r\nKathmandu\r\n'.encode('utf-8-sig'))
    assert load_vocabulary(path) == 'Pawan Dahal, Kathmandu'
