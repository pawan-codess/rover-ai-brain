# ROVER project context

Windows is the voice test host. The recoverable Groq SDK checkpoint is
`rover-windows-groq-checkpoint-20261124` at `5bd6a5e`.

## Latest change

2026-12-29, branch `claude/nifty-johnson-e6xuxp`, not merged: the `local-llm`
work (pull request #25: llama-server `local` provider, fine-tuning kit in
`training/`) merged onto main `e294c15`, which holds the December fixes (#23).
Only README, architecture and status wording conflicted. The local model keeps
its short prompt; cloud models get the fuller context. Local pytest: 306 passed,
10 skipped, 73% coverage; ruff clean; snapshot unchanged from main. 6,040 code
lines (5,751 on main), 3,434 test lines, 2,494 Markdown words excluding AGENTS.md. Main `e294c15`:
Ubuntu and Windows passed. Unverified: a real local model, the Colab notebook, voice with it, Pi
speed, and the first Hey Rover models, which fail calibration badly.

## Queued work

Owner: merge this branch; voice-test the new wording; try `-WhisperModel base.en`;
record Hey Rover; test on a Raspberry Pi and with teammate modules. Reminders
stay silent for unknown faces (owner decision).

## Verification status

| Area | Verified | Still unverified |
|---|---|---|
| Windows voice and cloud | Owner voice test 19 Dec: Jarvis wake, Whisper, crisis and reminder fixes. Earlier live Whisper/Piper/Groq turn. Groq listed 11 models and streamed a short reply in 719 ms. Mocked failover, cooldown and partial playback pass. | Current keys, generation access, audio, and repeated turns. |
| Wake | Generated clips went through mocked capture, real ONNX training/evaluation, and scratch installation. The short holdout was rejected. | Consented holdout, missed wakes and false wakes/hour. Jarvis is explicit testing only. |
| Replay and soak | Two-CPU Linux offline cold WAV handoff improved from 5.26 s to 2.91 s. Offline 1,000-turn simulation retained about 12 KiB Python and grew SQLite by 4 KiB after checkpoint. | 1,536 MiB cap, audible onset, live endpoint timing. |
| Linux and Pi | Ubuntu/Windows automated checks. Bash parsed and systemd verified with an available interpreter substituted. | Service startup, audio devices, ARM runtime, teammate workload and physical controller. |

See [tests](docs/TESTING.md), [wake checklist](docs/HEY_ROVER.md) and
[deployment](deployment/README.md). Disconnect motors before integration.
