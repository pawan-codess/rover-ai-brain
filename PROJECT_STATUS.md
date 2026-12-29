# ROVER project context

Windows is the voice test host. The recoverable Groq SDK checkpoint is
`rover-windows-groq-checkpoint-20261124` at `5bd6a5e`.

## Latest change

2026-12-29, branch `local-llm`, not merged. Version 2 of the local model: a friendly,
professional persona; the user's name and reminders are passed to the model; training data
rebuilt (1,996 examples, 53 held-out tests); the notebook trains LFM2.5-1.2B and
Qwen3-0.6B side by side. Local pytest: 193 passed, 10 skipped. The notebook passed a
full dry run with tiny stand-in models on CPU. Unverified: the real models on a T4,
answer quality, and speed on the Pi.

## Previous change

2026-12-20. Chose Raspberry Pi OS Lite (64-bit), current release, shared by all
modules. Its Python 3.13 could not install the wake package (`tflite-runtime`
has no 3.12+ wheel; ROVER uses ONNX only), so openWakeWord now installs without
dependencies from `requirements-wake.txt`. Ubuntu CI now uses 3.13 and loads a
wake model. Local pytest: 193 passed, 6 skipped, 73% coverage. 5,610 non-test
code lines, 2,936 test lines, 2,219 Markdown words excluding AGENTS.md.
Last verified main merge: `10f675026a01b41ba5e857ed0c577e00577e1175` (Ubuntu
and Windows passed); this change awaits its own merge. Installation on a real
Pi's ARM processor remains unverified; ARM wheels were only resolved by pip.

## Queued work

Engineering items 1–11 are complete. No further engineering work is queued.

Owner-only: record consented Hey Rover audio; test endpoint waits with live
speech; measure on a Raspberry Pi; test with teammate modules.

## Verification status

| Area | Verified | Still unverified |
|---|---|---|
| Windows voice and cloud | Earlier live Whisper/Piper/Groq voice turn. Groq listed 11 models and streamed a short reply in 719 ms. Mocked failover, cooldown and partial playback pass. | Current keys, generation access, audio, and repeated turns. |
| Wake | Generated clips went through mocked capture, real ONNX training/evaluation, and scratch installation. The short holdout was rejected. | Consented holdout, missed wakes and false wakes/hour. Jarvis is explicit testing only. |
| Replay and soak | Two-CPU Linux offline cold WAV handoff improved from 5.26 s to 2.91 s. Offline 1,000-turn simulation retained about 12 KiB Python and grew SQLite by 4 KiB after checkpoint. | 1,536 MiB cap, audible onset, live endpoint timing. |
| Linux and Pi | Ubuntu/Windows automated checks. Bash parsed and systemd verified with an available interpreter substituted. | Service startup, audio devices, ARM runtime, teammate workload and physical controller. |

See [tests](docs/TESTING.md), [wake checklist](docs/HEY_ROVER.md) and
[deployment](deployment/README.md). Disconnect motors before integration.
