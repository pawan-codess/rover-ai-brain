# ROVER project context

Windows is the voice test host. The recoverable Groq SDK checkpoint is
`rover-windows-groq-checkpoint-20261124` at `5bd6a5e`.

## Latest change

2026-12-19. Fixed nine phrase and reminder bugs (crisis wording, "p.m.",
spoken durations, "set a reminder", list phrasings, everyday "my ... is"
sentences, and default reminders for a recognized user). Each has a test.
Local pytest: 229 passed, 10 skipped, 71% coverage; ruff clean; snapshot unchanged.
5,565 non-test code lines (.py, .ps1, .sh), 3,039 test lines and
2,176 Markdown words excluding AGENTS.md. Pending pull request, not merged.
Verified main: `10f675026a01b41ba5e857ed0c577e00577e1175`, Ubuntu and Windows passed.
The fixes are checked by text tests only, not yet by spoken voice.

## Queued work

Waiting on the owner: should a named user's reminder be spoken to an unknown
face? It stays silent for now. Connecting teammate modules waits for a plan.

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
