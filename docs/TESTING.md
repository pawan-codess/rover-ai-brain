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

Asset downloads for Vosk, Whisper, Piper and llama.cpp were blocked in the earlier Linux host run. Later Windows voice testing exercised Whisper and Piper.
Wake smoke fixtures are in `tests/data` upstream at [openWakeWord](https://github.com/dscripka/openWakeWord).
Live pytest flags are listed in `tests/test_live_models.py`. Constructor mocks in
`tests/test_model_lifecycle.py` check that STT and Piper retain loaded models across turns.
Vosk intentionally opens a new recognizer for each utterance; wake reuses one model across clips.
The default wake phrase is **Hey Rover** once its validated model is installed. In voice mode, `stop` requests controller stop and ends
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

## Windows setup and voice checks

From the repository root in PowerShell with Python 3.11 installed:

```powershell
git switch main
git pull --ff-only origin main
py -3.11 install.py
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Setup -TestJarvis
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Inspect
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -TestJarvis
```

Setup downloads Whisper tiny.en, Piper Ryan medium and openWakeWord assets. Omit
`-TestJarvis` once a validated Hey Rover model is installed. Model files live under
`%LOCALAPPDATA%\ROVER\models`, apart from wake feature assets in the virtual environment.
Use `-InputDevice` and `-OutputDevice` with indices from `-Inspect`. On capture failure,
check Windows desktop microphone permissions and try the matching MME device.
Use `-Setup -WhisperModel base.en` to install base.en for comparisons. To switch
voices, run `-InstallVoice -Voice en_US-ryan-low` (or `en_GB-alan-low`), then use
the same `-Voice` with `-SampleVoice` or runtime. Ryan medium uses 22.05 kHz;
the low Piper voices use 16 kHz. Existing LJSpeech installations remain usable.

With `-VerboseAudio`, check repeated wakes, silence, natural pauses, follow-up expiry,
goodbye, hardware reconnection and playback echo. Run the Einstein question with
“when was he born?” and “where?” follow-ups. Save a fact, restart and clear history
while retaining the fact. Try a daily reminder and “Remind me at 5 to eat” followed by
“pm”. In the simulator check controller mode switching and rejected movement. Test
cloud fallback by disconnecting the network; if using local fallback, stop that
server in a separate test. For voice fact confirmation, try “no”, “actually Pawan
Dahal” or “spell P A W A N space D A H A L”, then “yes” or “cancel”. Check that
unconfirmed drafts stay out of history.

The default endpoint is 800 ms and the initial speech wait is approximately three
seconds. Compare `-EndpointMs 640` on the same clips and quiet/noisy conditions;
record cutoffs as well as latency. Endpoint and minimum speech durations use 80 ms
frames. Wait until the optional `-WakeBeep` ends before speaking. First device write
is a software proxy for audible onset. Stream reading can overlap playback, as
exercised in regression tests. Physical overlap and current end-to-end timings
still need a laptop measurement.

## Cloud and recognition comparisons

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-groq.txt
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -CheckCloud -GroqModel openai/gpt-oss-120b
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Online -Cloud groq -BackupCloud gemini -GroqModel openai/gpt-oss-120b -TestJarvis
```

Enter keys at the hidden prompt and approve the short streaming probe if authorized.
The checker lists models first and reports first text and completion without fallback.
Add `-BackupCloud gemini` to check both providers, or `-Preflight` to the online
launch to require both checks before voice startup. The SDK uses zero automatic
retries and exposes bounded redacted errors, including Cloudflare code 1010 when
present. For access failures check [Groq model permissions](https://console.groq.com/docs/model-permissions)
or share sanitized diagnostics with Groq support. Raspberry Pi OS 64-bit uses the
same requirements file; Python 3.11 ARM64 wheel resolution was checked, with native
execution pending.

The Windows GPT-OSS 120B SDK check listed 11 models and returned first text and
completed at 719 ms. The user subsequently reported successful voice interaction.
Playground separately reported 119 ms and 475 tokens/s. The original urllib 403
body and post-fix end-to-end timings were unavailable. Earlier Gemini testing saw
two HTTP 503s and two timeouts in eight requests, 1.36–4.25 s to first text and
roughly 6.1 s before fallback on failures. Whisper took about 420 ms and Piper
startup was fast.

Use `-BenchmarkCloud` with the same cloud/model flags for fixed prompts, timings
and failure counts. Compare GPT-OSS 120B with the configured default GPT-OSS 20B
or another authorized model via `-GroqModel`. Gemini defaults to 3.1 Flash-Lite;
`ROVER_MODEL` and `ROVER_GEMINI_SECONDARY_MODEL` allow comparisons where supported.
Check project access and quotas first. Report first text, first speakable phrase,
total time, failures and reply quality. Use `ROVER_CLOUD_TIMEOUT` to compare
against the default 4.8 s first-phrase budget. Optional local inference can be
tested with `llama-server -m MODEL.gguf --host 127.0.0.1 --port 8080 -t 2`,
`-Local` for the launcher and `python -m tools.compare_providers local --rounds 3 --show-replies`
for direct comparison.

Use identical consented clips and a private JSON manifest such as
`[{"wav":"gym.wav","text":"At four o'clock in the evening"}]`:

```powershell
$models = "$env:LOCALAPPDATA\ROVER\models"
.\.venv\Scripts\python.exe -m tools.compare_whisper "C:\path\to\clips.json" `
    "$models\whisper-tiny.en" "$models\whisper-base.en"
```

Compare word error rate, empty transcripts and median transcription time. Repeat
with `--vocabulary-file PATH --hint-mode hotwords` or `--hint-mode initial_prompt`.
The private UTF-8 vocabulary file has one phrase per line; use `-VocabularyFile PATH`
to enable hotwords in the launcher. Recognition gains remain unmeasured. For the
WAV pipeline benchmark use the installed model paths with `--whisper-model` and
`--piper-model`, and opt into cloud using `--online` only when authorized.

## Hey Rover training and installation

Record consented 16 kHz mono PCM16 clips with Nepali-accented speakers, varying
pronunciation, speed, distance and background noise. Include TV, conversation and
near matches such as “Hey Robert” as negatives. Separate speakers and sessions
across training, calibration and evaluation. Trim trailing silence on training
positives. Keep recordings and weights private and outside Git.

```powershell
$data = "$env:LOCALAPPDATA\ROVER\wake-dataset"
$model = "$env:TEMP\hey_rover.onnx"
.\.venv\Scripts\python.exe -m pip install scikit-learn onnx
.\.venv\Scripts\python.exe -m tools.record_wake $data train positive --count 20
.\.venv\Scripts\python.exe -m tools.record_wake $data train negative --count 20
```

Repeat capture with `calibration` and `eval` in place of `train`. Use `--device INDEX`
and `--seconds` to adjust capture. With the setup assets installed, train and check
settings using the same private dataset:

```powershell
.\.venv\Scripts\python.exe -m tools.train_wake $data $model
.\.venv\Scripts\python.exe -m tools.train_wake $data $model --calibrate --consecutive 3
.\.venv\Scripts\python.exe -m tools.train_wake $data $model --evaluate-only --threshold 0.5 --consecutive 3
```

Substitute calibration settings for the held-out check. Measure misses and false
activations by condition, false wakes per hour on continuous target audio, and
inference latency on the Pi. The 4,838-byte synthetic prototype at threshold 0.5
missed 0/6 and falsely activated on 10/43 with one frame; three frames missed
1/6 and falsely activated on 2/43, adding up to 160 ms. An earlier 0.9 threshold
still falsely activated on 8/43. The prototype was rejected for deployment.

Install a model only after it passes real-audio evaluation:

```powershell
$wake = "$env:LOCALAPPDATA\ROVER\models\wake"
New-Item -ItemType Directory -Force -Path $wake | Out-Null
Copy-Item -LiteralPath $model -Destination "$wake\hey_rover.onnx"
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -WakeThreshold 0.5 -WakeConsecutive 3
```

Use the validated settings in the launch command. The Linux default model path is
`~/.local/share/ROVER/models/wake/hey_rover.onnx`; `ROVER_WAKE_MODEL` sets an alternate
path. The trained model determines the wake phrase. “Call yourself…” changes Rover's
conversational name. Until a validated model is installed, use `-TestJarvis` for
wake testing. [Upstream training guide](https://github.com/dscripka/openWakeWord#training-new-models)
