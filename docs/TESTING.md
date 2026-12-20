# Test and measurement procedures

Use Python 3.11 or newer. Install PortAudio and eSpeak for local audio tests. Desktop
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

Test wake, pauses, echo, follow-ups, reconnect, fact corrections and reminders.
Repeat offline. Use `python -m tools check-cloud groq gemini` with authorized keys
and approve the generation probe. For 403s check [model permissions](https://console.groq.com/docs/model-permissions).
Use `python -m tools compare-providers --help` for first text, first phrase and total.

Use consented private 16 kHz mono PCM16 WAVs with
`python -m tools compare-whisper --help` for word errors and latency.
Its JSON manifest accepts `[{"wav":"gym.wav","text":"At four o'clock"}]`.
Test vocabulary with a UTF-8 file, one phrase per line. Install optional Vosk
with `python -m pip install -r requirements-vosk.txt`.

Use `python -m tools profile core` (or `vad` or desktop `silero`).
Use `python -m tools benchmark INPUT.wav --help` for WAV reply readiness and
synthesis. Include 0.5 s of ambient audio. `--fixture-transcript` mocks STT.

For a real wake model, follow the [Hey Rover checklist](HEY_ROVER.md).

## Voice resource budget on Linux

In the voice environment, set model paths and your cloud key privately. Run from
the repository root.

```bash
systemd-run --user --scope -p MemoryMax=1536M -p MemorySwapMax=0 \
  "$(command -v python)" -m tools.pi_profile voice --online \
  --wake-model "$WAKE_MODEL" --whisper-model "$WHISPER_MODEL" --piper-model "$PIPER_MODEL"
```

Rover and the dummy worker share two logical CPUs. Repeat the same wake and
question, then idle. JSON reports timings, peak and post-release memory.
For headless WAV replay use `--wake-wav`, `--speech-wav`, and `--no-speaker`.
Use `--host-mode native` without systemd for existing host limits. Repeat on the
target with teammate workloads. First device write is a software proxy.
Measure audible onset with loopback and check for speech cutoffs. The default
endpoint is 800 ms. Set a suggested budget with `--target-ms`.
