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

## Laptop walkthrough

Save a fact, restart, and clear history while retaining the fact. Try a daily reminder and
`Remind me at 5 to eat` followed by `pm`. Run the simulator to check switching and rejected movement.
Open the browser demo. In voice mode test wake, follow-up expiry, `goodbye`, and device reconnection.
With authorized cloud credentials and a local LLM, disconnect the network, then stop the local
server to exercise both fallbacks.

## Windows laptop voice

Use the existing Python 3.11 virtual environment. Commands below use Windows PowerShell 5.1.
From the repository, run `powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Inspect`
to see the Git revision, CPU, RAM, drive space, Python and audio devices. Execution policy applies
only to the new PowerShell process.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Setup
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1
```

Setup explicitly downloads Whisper tiny.en, the Piper LJSpeech medium English voice and the
openWakeWord feature assets. See the [Hey Rover section](#hey-rover-training-and-installation). Whisper and Piper live under `%LOCALAPPDATA%\ROVER\models`.
Wake assets live in the ignored virtual environment. This setup uses no PyTorch. Piper's
[voice model card](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ljspeech/medium/MODEL_CARD)
documents the public-domain training dataset and mono 22,050 Hz output. Start with tiny.en on
CPU INT8 and two threads. Use `-Setup -WhisperModel base.en` and `-WhisperModel base.en`
to install and compare the larger model only if tiny.en accuracy needs improvement.

Use `-InputDevice 1 -OutputDevice 3` with the appropriate indices from `-Inspect` if laptop
defaults are wrong. ROVER requests 16 kHz mono PCM input and the voice's native output rate.
If Windows refuses input, check microphone access for desktop apps and try the matching MME
device before changing hardware settings.

For intelligence, create a key in [Google AI Studio](https://aistudio.google.com/apikey).
Run the launcher with `-Online` only if you authorize requests and any applicable charges.
The script prompts for the key locally without echo and restores the prior environment after
exit. The default is [Gemini 3.1 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite).
Only transcript text, recent conversation and relevant stored facts go to Gemini.
Add `-Local` if a llama.cpp server is already running locally to enable local fallback.

Say the wake phrase shown at startup, then ask who Einstein was. Ask when he was born and where, each
within eight seconds after the reply. Save and recall your favorite food, set a reminder in
two turns, and say goodbye. Check that silence returns to wake mode and that playback does
not wake the assistant. Test with speakers and then headphones if echo is suspected.

Use a consented 16 kHz mono PCM WAV with the benchmark command above and the installed model paths.
Add `--piper-model` and, only with authorization, `--online`. Compare the same clip on tiny.en and
base.en. Use Windows Task Manager for process CPU and memory during the run. Benchmark output covers
initialization, synthesis and response readiness. Time to first audible playback requires a device
measurement. Keep recordings and keys out of Git.

### Interaction diagnostics and male voices

To add the preferred voice without reinstalling Whisper or deleting the existing voice:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -InstallVoice
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Online -VerboseAudio
```

Pass `-Voice en_US-ryan-low`, `-Voice en_GB-alan-low`, or `-Voice en_US-ljspeech-medium` to
select a voice. Pass the same selection to `-InstallVoice` and then `-SampleVoice` to save
a WAV with the same audition sentence in the local model directory. Ryan medium needs Piper
1.5 or later. The default uses an existing LJSpeech installation until Ryan is installed.
Ryan medium is 63.2 MB and 22.05 kHz. Ryan low and Alan low are both 63.1 MB and 16 kHz.
Their lower sample rate makes them useful Pi comparison candidates, with runtime and perceived
quality still to be measured. The Ryan cards list CC BY-NC-SA 4.0 for the training dataset.
See [Ryan medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ryan/medium/MODEL_CARD),
[Ryan low](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ryan/low/MODEL_CARD),
and [Alan low](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_GB/alan/low/MODEL_CARD)
for terms. Cloud TTS would add an external dependency, network latency, and possible charges.

Normal diagnostics show stages, speech, replies, and fallback without frame logs or new files.
Verbose mode adds wake score and inference time for the triggering frame and VAD context.
At the default `-WakeThreshold 0.5`, test repeated wake and background speech before adjusting
in small increments. A higher score threshold favors fewer false wakes. The default initial
wait is about three seconds, independent of `-EndpointMs 800`; try 640 only if natural pauses
remain intact. Endpoint and `-MinSpeechMs` use 80 ms increments. Adjust `-VadThreshold` if speech
is consistently rejected, and `-FollowupSeconds 8` to suit conversation cadence. The optional
`-WakeBeep` pauses the microphone. Wait for the chime to end before speaking.

The first device-write timing is a software proxy; the acoustic onset also includes output
buffering and hardware delay. The network reader can receive text while the audio thread
is playing earlier phrases. Its completion timing measures the network worker; bounded queue
backpressure can delay it on long streams. Gemini voice uses
[streamGenerateContent](https://ai.google.dev/api/generate-content#method:-models.streamgeneratecontent)
and keeps the portion already spoken on interruption. Compare laptop stage timings under the same
device, model and noise conditions. A simulated turn and hosted recordings cannot establish laptop
or Pi latency. To check sustained conversation, ask the Einstein follow-ups, pause during a
sentence, try a quiet turn, say goodbye, then wait through an unanswered wake. Also check for
speaker feedback and provider fallback with internet disconnected.


### Gemini reliability and latency checks

The laptop reported four failed calls out of eight (two HTTP 503s and two timeouts), first text
in 1.36–4.25 seconds, and fallback taking about 6.1 seconds on failures. Whisper took about
420 ms and Piper was fast. Use those numbers as the comparison baseline. Google documents
[503 as temporary overload or downtime](https://aistudio.google.com/docs/api-errors).
The timeout reports alone do not identify where the request stalled.

The next voice run uses a 4.8-second budget to produce the first speakable cloud phrase. Set
`ROVER_CLOUD_TIMEOUT` to adjust it. One HTTP 503 before a response opens can retry after
200 ms if there is enough time. Server delays up to 500 ms are respected. A timeout
skips immediate retry and pauses new requests to that model for 15 seconds initially or
30 seconds on repeated failure. Two unsuccessful 503 turns also trigger a cooldown.
Authentication, model-access and rate-limit errors trigger longer cooldowns. The terminal
still reports the reason. Local llama.cpp has its own start budget and remains opt-in.

[Gemini 3.1 Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.1-flash-lite) stays
the default. For an opt-in A/B run, set `ROVER_MODEL` to
[`gemini-3.5-flash-lite`](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite)
or [`gemini-3.6-flash`](https://aistudio.google.com/docs/models/gemini-3.6-flash).
Check access and pricing for your Google project before testing. All three use minimal thinking
for voice requests. To use a secondary instead of the same-model retry, set
`ROVER_GEMINI_SECONDARY_MODEL` to a different model. The primary leaves up to 1.5 seconds
of the shared budget for the secondary. It receives the original question and context.
The terminal shows which model is being tried. Clear the variable to disable the secondary.
Use `-Local` with a running llama.cpp server if you need a fallback independent of Gemini.

Compare first-text latency, first device write and failure rate across repeated turns.
Try `-EndpointMs 640` for a separate run with your natural sentence pauses.
Synthetic tests confirm that 640 ms ends a turn during a 720 ms pause and 800 ms preserves it.
The potential gain is 160 ms, so 800 ms remains the default pending a good laptop result.
The overlap test uses an injected network stream and playback callback. Actual laptop overlap,
new failure rates and paid or free-tier Gemini inference were not measured here.


## Hey Rover training and installation

Normal launch expects a custom `hey_rover.onnx` in `%LOCALAPPDATA%\ROVER\models\wake`.
The Linux default is `~/.local/share/ROVER/models/wake/hey_rover.onnx`. An alternate path
can be set with `ROVER_WAKE_MODEL`. `Call yourself ...` changes the conversational name.
The wake phrase comes from the trained model. Startup reports the selected wake model.

Record consented, mono 16 kHz PCM16 WAV clips. Put clips in
`train/positive`, `train/negative`, `eval/positive`, and `eval/negative` under one folder.
Trim trailing silence on training positives. Keep speakers in the evaluation split
separate from training. Include Nepali-accented English at varied distances and speaking
speeds, close negative phrases like “Hey Robert”, and room noise. Evaluate quiet and
noisy groups separately. The tool reports clip-level false activations and misses.
For false wakes per hour, also run prolonged continuous background audio on the target.
See the [upstream custom model guide](https://github.com/dscripka/openWakeWord#training-new-models).

```powershell
.\.venv\Scripts\python.exe -m pip install scikit-learn onnx
.\.venv\Scripts\python.exe -c "from openwakeword.utils import download_models as d; d(['hey_rover'])"
.\.venv\Scripts\python.exe -m tools.train_wake "C:\path\to\wake-dataset" "$env:TEMP\hey_rover.onnx"
```

Install only after validating against held-out real recordings. Run these from the repo:

```powershell
$wake = "$env:LOCALAPPDATA\ROVER\models\wake"
New-Item -ItemType Directory -Force -Path $wake | Out-Null
Copy-Item -LiteralPath "$env:TEMP\hey_rover.onnx" -Destination "$wake\hey_rover.onnx"
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1
```

Use `--evaluate-only`, with
`--threshold 0.75` or another score, to run inference against a different evaluation split.
Keep model files and recordings outside Git. The experimental Linux head was 4,838 bytes.
At 0.5 it missed 0/6 held-out synthetic positives and falsely activated on 10/43 negatives
(40 synthetic and three upstream recordings). At 0.9 it still falsely activated on
8/43. This head was rejected for deployment. Genuine Nepali-accented positives, distance,
room-noise results and Pi latency remain unverified.

Until an acceptable model is installed, add `-TestJarvis` to use the old model explicitly.
If its assets are absent, use `-Setup -TestJarvis` once to install them. Text mode requires
no wake model.

## Conversation and provider comparisons

Groq with `openai/gpt-oss-20b` is the first candidate to try as primary, with Gemini 3.1 Flash-Lite
as a backup. Groq documents OpenAI-compatible chat completions, paid pricing and Free Plan
quotas (30 RPM and 1,000 RPD for this model when checked). Verify your account's limits before
using it. Cerebras documents an OpenAI-compatible endpoint and hosted models but was left out
of routing until its account limits and the same voice prompts can be tested. Availability,
quality, and end-to-end latency still need a laptop A/B. A same-vendor Gemini model can also
be configured, but shares the Gemini service. For no-cloud experiments, a small local
Qwen2.5-0.5B-Instruct GGUF is a size-first llama.cpp candidate. Measure quality and memory
under the Pi's actual workload. With a local GGUF and llama.cpp installed, use
`llama-server -m PATH_TO_GGUF --host 127.0.0.1 --port 8080 -t 2` and launch ROVER
with `-Local`. [Groq models](https://console.groq.com/docs/models) ·
[Groq limits](https://console.groq.com/docs/rate-limits) ·
[Cerebras](https://inference-docs.cerebras.ai/) ·
[Qwen GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Online -Cloud groq -BackupCloud gemini
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Online -Cloud groq -BackupCloud gemini -BenchmarkCloud
```

For voice, add `-TestJarvis` until an accepted Hey Rover model is installed. The
launcher securely prompts for the selected keys and restores its environment on exit.
Cloud sends text and relevant memory to your selected services. Benchmarks send fixed
example prompts directly, with no user memory, and may consume quota. They report median,
p95 and failed calls. Read sample replies to grade factual correctness, contextual relevance
and conversational tone. For loopback-only testing, run
`python -m tools.compare_providers local --rounds 3 --show-replies`.
Provider budgets and the immediate OLED/terminal thinking state remain in place. No audible
waiting filler is inserted, so it cannot delay actual speech. Already buffered short
phrases can be grouped while the network reader and audio playback remain concurrent.

For Whisper comparison, record the same consented clips beside a JSON manifest like
`[{"wav":"gym.wav","text":"At four o'clock in the evening"}]`. Run:

```powershell
$models = "$env:LOCALAPPDATA\ROVER\models"
.\.venv\Scripts\python.exe -m tools.compare_whisper "C:\path\to\clips.json" `
    "$models\whisper-tiny.en" "$models\whisper-base.en"
```

The tool reports median transcription time, word-error rate, and empty transcripts. The
installed faster-whisper API supports hotwords, but the runtime leaves hints and defaults
unchanged until there is evidence of benefit. Unclear times get a clarification. An empty
transcription result gets one bounded retry window. The 800 ms default endpoint stays
in place while representative pause tests are pending. Keep Ryan available and compare
perceived prosody on actual audio before changing the speaking rate.

## Windows validation checkpoint

### Diagnose Groq before speaking

From the repo, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -CheckCloud
```

Enter the Groq key at the hidden prompt. Approve the short completion if you want to
verify actual streaming generation. The checker lists models first, then sends the same
small prompt directly to the selected provider. It reports first text and completion
time and never falls back while checking. Add `-BackupCloud gemini` to check Gemini
separately. Use `-Online -Cloud groq -BackupCloud gemini -Preflight` to verify both before
starting voice. A failed or skipped preflight stops startup.

If GPT-OSS 20B is blocked, verify a listed model you are allowed to use before selecting it.
For example, rerun `-CheckCloud -GroqModel qwen/qwen3.8-27b` if your key lists it.
The Qwen candidate uses the documented no-reasoning setting. Select the same model
on launch only once its completion passes. Compare it with the default GPT-OSS 20B
using `-BenchmarkCloud` and the same `-GroqModel` option in separate runs. Benchmark
output includes first text, first speakable phrase, total text and failures. Score usefulness
from the displayed replies. These timings exclude microphone and audio playback.

A project model block is configured in [Project Settings → Limits](https://console.groq.com/settings/project/limits).
Allow only the intended model or ask the project admin. An organization block requires
an organization admin at [Organization Settings → Limits](https://console.groq.com/settings/limits).
Only change settings you control. A 403 with a different error code can have another cause.
See [Groq model permissions](https://console.groq.com/docs/model-permissions) and
[error codes](https://console.groq.com/docs/errors). The remote Linux session has no keys;
its HTTPS proxy also refuses this destination. That response does not diagnose the laptop 403.

### Record and calibrate Hey Rover

Use separate sessions and speakers for training, calibration and final evaluation.
Record consented natural Nepali-English utterances across distances, speed and noise.
Use negative clips of ordinary conversation, TV and near sounds like “Hey Robert”.
Keep active speakers and recording files private.

```powershell
$data = "$env:LOCALAPPDATA/ROVER/wake-dataset"
$model = "$env:TEMP/hey_rover.onnx"
.\.venv\Scripts\python.exe -m tools.record_wake $data train positive --count 20
.\.venv\Scripts\python.exe -m tools.record_wake $data train negative --count 20
```

Repeat those commands with `calibration` and `eval` using held-out audio. Use
`--device INDEX` to select the microphone and `--seconds` to set each capture length.
Train with the command in [Hey Rover training and installation](#hey-rover-training-and-installation).
Then choose settings on calibration clips and check them once on held-out evaluation clips:

```powershell
.\.venv\Scripts\python.exe -m tools.train_wake $data $model --calibrate --consecutive 3
.\.venv\Scripts\python.exe -m tools.train_wake $data $model --evaluate-only --threshold 0.5 --consecutive 3
```

Substitute the chosen threshold and count in the final command. The new trainer
emphasizes difficult training negatives. In a hosted experiment, the revised 4,838-byte
head at threshold 0.5 still had 10/43 false clips and 0/6 misses with one frame. Three
consecutive frames reduced false clips to 2/43 and missed 1/6 synthetic positives.
The extra frames add up to 160 ms of confirmation delay. These clip results still
do not qualify the model for deployment. Keep `-TestJarvis` for testing until a real
Hey Rover model passes. On deployment, match the validated settings with
`-WakeThreshold` and `-WakeConsecutive`.

### Recognition and personal details

Create a private UTF-8 file with one phrase per line, for example `Pawan Dahal`,
`Kathmandu`, `Budhanilkantha`, `Nepal` and `Rover`. Run with
`-VocabularyFile PATH` to enable local Whisper hotwords. Compare tiny.en and base.en
on identical private clips with [the Whisper benchmark](#conversation-and-provider-comparisons).
Run first without the vocabulary, then with `--vocabulary-file PATH --hint-mode hotwords`
or `--hint-mode initial_prompt`. Compare word error rate and median transcription time.
Tiny.en remains available. No local accuracy improvement has been established here.

Voice facts require confirmation. Say “no,” then “actually Pawan Dahal,” or
“spell P A W A N space D A H A L.” Say “yes” to save the corrected value or “cancel”
to leave the previous value alone. Unconfirmed drafts stay out of persistent history.
In the text interface, `Remember name = Pawan Dahal` edits the name directly.

On the laptop, first check authenticated Groq generation. Then test a name correction,
an offline reminder and the same provider prompts. The expectation is fewer needless
cloud requests and fewer incorrect saved facts; physical wake accuracy and end-to-end
latency still require your recordings and device measurements.

### Groq SDK transport and GPT-OSS 120B

Update from the repository root in Windows PowerShell:

```powershell
git fetch origin
git switch --track origin/feature/groq-sdk-transport
./.venv/Scripts/python.exe -m pip install -r requirements-groq.txt
powershell -NoProfile -ExecutionPolicy Bypass -File ./rover-voice.ps1 -CheckCloud -GroqModel openai/gpt-oss-120b
```

For an existing local branch, switch to it and run `git pull --ff-only`. Enter your
Groq key at the hidden prompt and approve the small streaming completion. The model
list and completion both use the official Groq SDK; the checker makes no fallback call.
Playground success is useful model evidence, while the checker verifies your project key
and laptop transport. Its first-text and total times measure the API call, separate from
Playground and voice latency.

Once the streamed check passes, start with the same model and Gemini backup:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ./rover-voice.ps1 -Online -Cloud groq -BackupCloud gemini -GroqModel openai/gpt-oss-120b -TestJarvis
```

Drop `-TestJarvis` only once your validated Hey Rover model is installed. You can use
another model with `-GroqModel` or `ROVER_GROQ_MODEL`. The default stays GPT-OSS 20B
unless you specify a model. The launcher restores credentials and model settings on exit.

For Python 3.11 on Raspberry Pi OS 64-bit, install the same optional requirements in your
virtual environment with `python -m pip install -r requirements-groq.txt`. Wheel resolution
was verified against Linux aarch64, including the compiled pydantic-core dependency.
Native Pi execution and authenticated inference still need target testing.

The SDK runs with zero automatic retries so Rover retains its own timeout and fallback policy.
Diagnostics show bounded, redacted text from JSON and non-JSON failures, including edge code 1010
when present. If the SDK still reports an edge rejection, share the sanitized diagnostic with
Groq support. For project or account restrictions, use only an authorized model or ask the
administrator. See the [official SDK](https://github.com/groq/groq-python) and the
[reported urllib incident](https://github.com/devinilabs/claude-watch/issues/2).
