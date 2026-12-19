# ROVER project context

Windows is the voice test host. The recoverable Groq SDK checkpoint is
`rover-windows-groq-checkpoint-20261124` at `5bd6a5e`.

## Latest change

2026-12-19, pull request from `claude/nifty-johnson-e6xuxp`, not merged: nine
reviewed phrase bugs fixed; plainer offline replies; fuller cloud context (name,
facts, reminders, weekday, ten exchanges, misheard-speech and no-actions rules);
tolerant offline wording; spoken reminder times; 400 ms speech pre-roll; no
markdown read aloud; PowerShell [Hey Rover guide](docs/HEY_ROVER.md).
Local pytest: 301 passed, 10 skipped, 71% coverage; ruff clean. Snapshot replies
30, 31, 35, 39, 41, 44, 46 and 56 changed on purpose. 5,732 code lines (5,502
before), 3,352 test lines, 2,281 Markdown words excluding AGENTS.md. Verified
main: `10f6750`, Ubuntu and Windows passed. Changes after the owner's first
voice test are unverified by voice.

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
