from install import unexpected_problems


def test_pip_check_ignores_only_the_skipped_tflite_runtime():
    output = (
        'openwakeword 0.6.0 requires tflite-runtime, which is not installed.\n'
        'piper-tts 1.9.2 requires onnxruntime, which is not installed.\n'
    )
    assert unexpected_problems(output) == [
        'piper-tts 1.9.2 requires onnxruntime, which is not installed.'
    ]
    assert unexpected_problems('No broken requirements found.\n') == []
