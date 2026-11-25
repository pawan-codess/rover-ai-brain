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

Pytest includes the conversation snapshot, mocked provider failures/streaming,
HTTP demo and controller simulation. Optional live test flags are in
`tests/test_live_models.py`. Use `python -m tools check-models --help` for eSpeak,
Piper, Vosk, Whisper, Silero and wake smoke checks. Wake fixture WAVs are in the
[upstream openWakeWord repository](https://github.com/dscripka/openWakeWord/tree/main/tests/data).
Legacy scripts and module entry points remain available.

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

Then use the [everyday Windows launch](../README.md#start-rover-on-windows).
Setup installs Whisper tiny.en, Piper Ryan medium and wake assets. Model files
live under `%LOCALAPPDATA%\ROVER\models`, with wake feature assets in the virtual
environment. Select devices from `-Inspect` using `-InputDevice` and `-OutputDevice`.
For capture failure, check desktop microphone permissions and try the matching
MME device. Use `Get-Command .\rover-voice.ps1 -Syntax` for launcher options.
On Linux follow the [deployment guide](../deployment/README.md).

## Voice and provider comparisons

Test wakes, natural pauses, silence, follow-up expiry, goodbye, reconnection and
speaker echo. Ask a factual question and two contextual follow-ups. Save and
correct a spoken fact, cancel an unconfirmed edit, restart and verify the saved
value. Try a daily reminder and “Remind me at 5 to eat” followed by “pm”.
Repeat with the network disconnected and check that local commands still work.

With authorized credentials, `python -m tools check-cloud groq gemini` checks
each provider independently. Approve the short generation probe to verify
streaming. For persistent 403s share sanitized diagnostics with support or check
[model access](https://console.groq.com/docs/model-permissions). Compare providers
using `python -m tools compare-providers --help`. Record first text, first speakable
phrase, total time, failures and reply relevance. Separate device-write timings
from measured acoustic onset. Test a shorter endpoint on identical speech and
record cutoffs. Default endpoint remains 800 ms.

For Whisper comparisons record consented mono PCM16 WAVs at 16 kHz with a
private manifest like `[{"wav":"gym.wav","text":"At four o'clock"}]`. Use
`python -m tools compare-whisper --help` to compare tiny.en/base.en, median
latency, empty transcripts and word errors. Use a private UTF-8 vocabulary
file with one phrase per line when comparing hotwords or initial prompts.

For host profiling use `TMPDIR="$PWD" python -m tools profile core`, or replace
`core` with `vad` or desktop `silero`. Use
`python -m tools benchmark INPUT.wav --vosk-model DIR --runs 3` for a WAV
pipeline comparison. Use up to 30 seconds with half a second of ambient audio.
The benchmark reports reply readiness and synthesis. Record playback and any
external model server RSS separately. `--fixture-transcript` simulates STT.
Repeat profiling with teammate workloads on the target.

## Hey Rover training and installation

Use consented 16 kHz mono PCM16 recordings from separate speakers and sessions
for each split. Include Nepali-accented positives at varied distances, speeds
and noise, and negatives such as TV and “Hey Robert”. Trim trailing silence on
training positives. Use the Python interpreter from the voice virtual environment
and install `scikit-learn` and `onnx`. With wake assets installed:

```sh
python -m tools.record_wake DATA train positive --count 20
python -m tools.record_wake DATA train negative --count 20
python -m tools.train_wake DATA hey_rover.onnx
python -m tools.train_wake DATA hey_rover.onnx --calibrate --consecutive 3
python -m tools.train_wake DATA hey_rover.onnx --evaluate-only --threshold 0.5 --consecutive 3
```

Repeat capture for `calibration` and `eval` before training; use the chosen
threshold and count on held-out audio. Measure false wakes per hour on target
background audio. Install only after real-audio validation by copying the
ONNX into `models/wake/hey_rover.onnx` under the platform's model directory.
Set `ROVER_WAKE_MODEL` for a different path. Until validated, use the explicit
Jarvis testing flag. See [current evidence](../PROJECT_STATUS.md).

## Voice resource budget on Linux

Activate the configured voice environment. Run from the repository root with
your installed model paths and cloud key already in the environment. For a
dedicated 1,536 MiB cgroup with swap disabled, use:

```bash
systemd-run --user --scope -p MemoryMax=1536M -p MemorySwapMax=0 \
  "$(command -v python)" -m tools.pi_profile voice --online \
  --wake-model "$WAKE_MODEL" --whisper-model "$WHISPER_MODEL" --piper-model "$PIPER_MODEL"
```

The profiler pins itself and one CPU-heavy dummy vision worker to the same two
logical CPUs. Say the wake phrase and the same open-ended question on each turn.
After the last reply, let Rover idle so it can sample RSS after releasing both
speech models. The first turn includes model loading. The JSON block includes
individual turns, stage medians, the largest post-speech contributor, process
peak RSS, cgroup peak memory where available, and before-use, warm and post-release RSS. Native libraries can retain
allocations after release, so the RSS change can differ from model size.

Use the same command on a Pi to compare under the same constraints. The report
includes the board model when Linux exposes it. Use `--host-mode native`
without the systemd wrapper to measure the host's existing limits. The dummy
worker runs in both modes. For repeatable input, pass `--wake-wav` and
`--speech-wav` with separate 16 kHz mono PCM16 clips. Add `--no-speaker` only
when replaying on a headless host. Set the same model files and flags on both
machines. Cloud first-text is null when the measured reply uses offline rules.

Voice latency starts at the last frame VAD classifies as speech and ends at
the first device write call, or the WAV handoff with `--no-speaker`. Use an
audio loopback recording to measure audible onset. The suggested total is
3,000 ms. To change it, pass
`--target-ms 'Last voiced frame to first device write=2500'`. Suggestions
are printed alongside the measurements.
