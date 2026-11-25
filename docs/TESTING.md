# Test and measurement procedures

Use Python 3.11. Install PortAudio and eSpeak for local audio tests. Desktop
Silero requires PyTorch even for ONNX. Keep private WAVs and weights outside Git.

```sh
python -m pip install pytest pytest-cov ruff -r requirements-groq.txt
python -m ruff check .
python -m ruff format --check .
python -m pytest -q -rs --cov --cov-report=term-missing
python -m tools --help
```

Pytest covers conversation snapshots, mocked providers, HTTP and simulated controls.
See `tests/test_live_models.py` for live flags and `python -m tools check-models --help`
for audio checks. Use [upstream wake fixtures](https://github.com/dscripka/openWakeWord/tree/main/tests/data).

Run `python -m tools doctor --test-jarvis` to check offline setup. Add `--online`
and select the same providers, model files and devices as your launcher. Online
doctor checks model lists without generating a reply. Use `--help` for options.

## Windows setup

From the repository root in PowerShell:

```powershell
git switch main
git pull --ff-only origin main
py -3.11 install.py
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Setup -TestJarvis
.\.venv\Scripts\python.exe -m pip install -r requirements-groq.txt
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Inspect
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -CheckCloud -GroqModel openai/gpt-oss-120b
```

Setup installs Whisper tiny.en and Piper Ryan under `%LOCALAPPDATA%\ROVER\models`.
Wake support assets live in the virtual environment. Use `-Inspect` for devices,
`-InputDevice` or `-OutputDevice` to select them, and check Windows microphone
permissions or MME if capture fails. See [daily launch](../README.md#start-rover-on-windows)
and [Linux setup](../deployment/README.md).

## Voice and provider comparisons

Check wake, natural pauses, silence, follow-up expiry, goodbye, reconnection and echo.
Ask a question with two follow-ups. Save, correct and cancel spoken facts, then
restart to check persistence. Try a daily reminder and clarify “Remind me at 5 to
eat” with “pm”. Repeat offline.

With authorized credentials run `python -m tools check-cloud groq gemini` and
approve the generation probe. For persistent 403s check [model access](https://console.groq.com/docs/model-permissions)
or share sanitized diagnostics. Use `python -m tools compare-providers --help`
to compare first text, first phrase, total time, failures and relevance.

For `python -m tools compare-whisper --help`, use private consented 16 kHz mono
PCM16 files and a manifest such as `[{"wav":"gym.wav","text":"At four o'clock"}]`.
Compare tiny.en/base.en speed, empty transcripts and word errors. Compare hotwords
and initial prompts with a private UTF-8 vocabulary file, one phrase per line.

Use `TMPDIR="$PWD" python -m tools profile core` (or `vad` or desktop `silero`).
For optional Vosk, run `python -m pip install -r requirements-vosk.txt` in the voice environment.
For WAV input use `python -m tools benchmark INPUT.wav --vosk-model DIR --runs 3`
with up to 30 seconds and 0.5 seconds of ambient audio. It reports reply readiness
and synthesis. Measure playback separately. `--fixture-transcript` mocks STT.

## Hey Rover training and installation

Use consented 16 kHz mono PCM16 recordings with separate speakers and sessions
per split. Vary Nepali accents, distance, speed and noise. Include TV and similar
phrases as negatives. Trim training positives. In the voice environment install
`scikit-learn` and `onnx` and confirm wake assets are installed.

```sh
python -m tools.record_wake DATA train positive --count 20
python -m tools.record_wake DATA train negative --count 20
python -m tools.train_wake DATA hey_rover.onnx
python -m tools.train_wake DATA hey_rover.onnx --calibrate --consecutive 3
python -m tools.train_wake DATA hey_rover.onnx --evaluate-only --threshold 0.5 --consecutive 3
```

Capture `calibration` and `eval` before training. Evaluate the chosen settings on
held-out audio, including false wakes per hour. After real-audio validation, copy
the ONNX to `models/wake/hey_rover.onnx` or set `ROVER_WAKE_MODEL`. Until then use
the explicit Jarvis testing flag.

## Voice resource budget on Linux

In the voice environment, set model paths and your cloud key privately. Run from
the repository root.

```bash
systemd-run --user --scope -p MemoryMax=1536M -p MemorySwapMax=0 \
  "$(command -v python)" -m tools.pi_profile voice --online \
  --wake-model "$WAKE_MODEL" --whisper-model "$WHISPER_MODEL" --piper-model "$PIPER_MODEL"
```

The process and dummy vision worker share two logical CPUs. Say the same wake
phrase and question each turn. Idle afterwards to sample RSS after model release.
JSON includes stage timings, bottleneck, peak RSS and cgroup memory when available.
Native libraries may retain memory after release. For replay use `--wake-wav` and
`--speech-wav` (separate 16 kHz mono PCM16 clips), plus `--no-speaker` if headless.
Offline replies have no cloud timing.

Repeat with identical assets and flags on the target, including teammate workloads.
Use `--host-mode native` without the wrapper for existing host limits. The profiler
reports the board when available. Timing uses the last frame classified as speech
and the first device write or WAV handoff. Measure audible onset with loopback.
The suggested 3,000 ms total is adjustable with
`--target-ms 'Last voiced frame to first device write=2500'`. Test shorter waits
with identical speech and check for cutoffs. The default remains 800 ms.
