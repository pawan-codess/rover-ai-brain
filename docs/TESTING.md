# Tests and measurements

Install voice with `python install.py --voice --wake-assets` on Python 3.11. Install system PortAudio
and eSpeak where needed. Linux Python 3.12 could not resolve openWakeWord's TFLite wheel. Check ARM64
wheels separately. Optional flags `--whisper`, `--piper`, and `--desktop-vad` install their matching
requirements profiles. Desktop Silero requires PyTorch even for ONNX. The tested CPU build used torch
and torchaudio 2.7.1+cpu. Keep private WAVs and model weights outside Git.

```sh
python -m pip install pytest pytest-cov ruff
python -m ruff check .
python -m ruff format --check .
python -m pytest -q -rs --cov --cov-report=term-missing
```

| Component | Verified and reproducible command | Still open |
|---|---|---|
| Core, transcript, controller simulation | `python -m pytest -q`; model failures and streaming are mocked | Physical controller and teammate modules |
| Browser | `python -m pytest -q tests/test_demo_http.py` | Rendering and browser speech |
| eSpeak | `python verify_models.py` generated a 54,512-byte WAV with eSpeak NG | Speaker output |
| Wake word | `python verify_models.py --wake-model WAKE.onnx --wake-wav POS.wav --negative-wav NEG.wav`; upstream Mycroft and Alexa fixtures gave 3 positive and 0 negative frames | Live accuracy and false activations |
| Silero and adaptive VAD | `python verify_models.py --silero` gave zero speech frames on silence; pytest tests adaptive RMS with synthetic PCM | Speech accuracy in noise |
| Vosk and Whisper | `python -m pytest -q tests/test_audio_backends.py tests/test_adaptive_audio.py` uses mocked recognition/setup | Run `python verify_models.py --vosk-model DIR --speech-wav WAV` or substitute `--whisper-model DIR` |
| Piper | Dependency installation and `python -m pip check` on Linux x86-64 | `python verify_models.py --piper-model VOICE.onnx` with weights |
| Gemini and llama.cpp | `python -m pytest -q tests/test_providers.py tests/test_streaming.py` uses mocks | `python verify_models.py --local-port 8080`; use `--cloud` with authorized credentials |
| Audio devices and Raspberry Pi | `python -m pytest -q tests/test_adaptive_audio.py` mocks overflow | Physical microphone, speaker, reconnection, and performance with vision active |

Asset downloads for Vosk, Whisper, Piper and the llama.cpp test were blocked in the prior run.
Wake smoke fixtures are in `tests/data` upstream at [openWakeWord](https://github.com/dscripka/openWakeWord).
Live pytest flags are listed in `tests/test_live_models.py`. Constructor mocks in
`tests/test_model_lifecycle.py` check that STT and Piper retain loaded models across turns.
Vosk intentionally opens a new recognizer for each utterance; wake reuses one model across clips.
The default wake phrase is **Hey Jarvis**. In voice mode, `stop` requests controller stop and ends
follow-up listening.

## Host measurements

On Linux x86-64, Python 3.11.17, compare baseline commit `8863d24` and optimization commit `7e4714a`.
Use the same disk directory and dependencies. Repeat on the Pi with `TMPDIR` pointing to its
filesystem rather than tmpfs.

```sh
export TMPDIR="$PWD"
python -m tools.pi_profile core
python -m tools.pi_profile vad
# Desktop only, with Silero installed
python -m tools.pi_profile silero
```

| Metric | Before | After |
|---|---:|---:|
| Energy VAD, µs/80 ms frame | 82.95 | 4.85 |
| Adaptive observation, µs/frame | 85.51 | 4.49 |
| Silero input conversion, µs/chunk | 47.47 | 2.58 |
| Silero processing, µs/two chunks | 450.27 | 322.90 |
| Median of 100 offline replies, µs | 1111.00 | 82.64 |
| Core process peak RSS, bytes | 25,808,896 | 26,402,816 |
| Peak tracked Python allocations, bytes | 32,194 | 31,730 |
| Kernel-accounted write bytes | 3,284,992 | 888,832 |
| History rows after normal restart | 200 | 200 |

Kernel counts measure host process I/O, not flash wear. RSS includes native libraries; tracemalloc
counts Python allocations and adds overhead. Windows RSS is unavailable. Host measurements do not
establish Pi performance.

Repeat the WAV pipeline with `python benchmark_pipeline.py INPUT.wav --vosk-model DIR --runs 3`.
Use consented mono PCM16 at 16 kHz, up to 30 seconds, with half a second of ambient audio.
`--fixture-transcript time` makes STT simulated; the prior mixed run measured 25.41 and 20.52 ms.
The tool measures complete reply readiness and synthesis; playback and external server RSS
are separate. Use `taskset` or a cgroup for host constraints and record both process RSS values.

## Laptop walkthrough

Save a fact, restart, and clear history while retaining the fact. Try a daily reminder and
`Remind me at 5 to eat` followed by `pm`. Run the simulator to check switching and rejected movement.
Open the browser demo. In voice mode test wake, follow-up expiry, `goodbye`, and device reconnection.
With authorized cloud credentials and a local LLM, disconnect the network, then stop the local
server to exercise both fallbacks.
