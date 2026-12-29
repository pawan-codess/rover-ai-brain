# ROVER project context

Windows is the voice test host. The recoverable Groq SDK checkpoint is
`rover-windows-groq-checkpoint-20261124` at `5bd6a5e`.

## Latest change

2026-12-29, pull request #23 from `claude/nifty-johnson-e6xuxp`, not merged,
now includes main `836dd8c` (Pi OS choice, PR #24). It fixes nine reviewed
phrase bugs and adds plainer offline replies, fuller cloud context (name, facts,
reminders, weekday, ten exchanges, misheard-speech and no-actions rules),
tolerant offline wording, spoken reminder times, 400 ms speech pre-roll, no
markdown read aloud and a PowerShell [Hey Rover guide](docs/HEY_ROVER.md).
Local pytest: 303 passed, 10 skipped, 73% coverage; ruff clean. Snapshot replies
30, 31, 35, 39, 41, 44, 46 and 56 changed on purpose. 5,751 code lines (5,610
on main), 3,376 test lines, 2,381 Markdown words excluding AGENTS.md.
Main `836dd8c`: Ubuntu and Windows passed. Unverified: changes after the owner's first voice test, and the first
Hey Rover models (v1, v2 on 58 positive clips) fail calibration badly.

## Queued work

Owner: tag and merge; voice-test the new wording; try `-WhisperModel base.en`;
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
