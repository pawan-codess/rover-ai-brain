# ROVER project context

Windows is the voice test host. The recoverable Groq SDK checkpoint is
`rover-windows-groq-checkpoint-20261124` at `5bd6a5e`.

## Latest change

2026-11-25. Safety follow-up and items 8–11 complete. Added doctor, a Pi service,
held-out wake evaluation with a recording checklist, and factual robot identity.
Local pytest: 183 passed, 10 skipped, 69% coverage. 5,550 non-test code lines,
2,777 test lines and 2,083 Markdown words excluding AGENTS.md.
Last verified main merge when written: `ca0cd110f9b1b6937dfdc2b67cbf7f6d4a749171`.
Ubuntu and Windows passed. See [main CI](https://github.com/pawan-codess/rover-ai-brain/actions/workflows/tests.yml?query=branch%3Amain) for the latest merge.
Real audio, Hey Rover accuracy, live cloud access and Pi operation remain unverified.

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
