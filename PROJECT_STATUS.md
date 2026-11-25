# ROVER project context

Windows is the current voice test host. The recoverable Groq SDK checkpoint is
`rover-windows-groq-checkpoint-20261124` at `5bd6a5e`. See [Windows launch](README.md#start-rover-on-windows)
and [Linux setup](deployment/README.md).

## Latest change

2026-11-25. Cloud-hardening items 1–4 are complete. Project handoff fields and the queue are restored, and Vosk has a separate optional install.
Last verified main merge: `880fff8ed9951a12b3890795b6ce4316735aee72`, Ubuntu and Windows passed.
Its local baseline was 136 passed, 10 skipped, 66% coverage, 4,903 non-test code lines, 2,205 test lines and 2,042 Markdown words excluding AGENTS.md.
Live audio, live cloud timing, the 1,536 MiB run and Pi integration remain unverified.

## Queued work

5. Failure-matrix and 1,000-turn soak tests.
6. Sensitive-message safety (self-harm, emergencies, medicine questions) with ROVER_EMERGENCY_TEXT, no hard-coded phone numbers.
7. Privacy commands (what do you store, delete everything, export my data).
8. `python -m tools doctor` readiness check.
9. deployment/rover.service for systemd.
10. One-page Hey Rover recording and training checklist.
11. Short robot-identity paragraph in the cloud system prompt plus offline replies for "are you a robot", "what is your name", "who made you".

Owner-only items (cannot be done by Codex): record consented Hey Rover audio; test real endpoint wait values with live speech; measure on a real Raspberry Pi; test with teammates' modules.

## Verification status

| Area | Verified | Still unverified |
|---|---|---|
| Windows voice | User successfully conversed using Whisper, Piper and Groq GPT-OSS 120B. SDK listed 11 models and streamed a short reply in 719 ms, including first text. | Post-fix end-to-end latency and reliability across repeated turns. The old urllib 403 cause was uncaptured. |
| Failover and playback | Regression tests cover timeouts, fallback, concurrent text reading/playback and spoken-prefix persistence. Earlier Windows Gemini testing had two 503s and two timeouts in eight turns, 1.36–4.25 s first text and about 6.1 s to fallback. | Current live Gemini backup and physical playback overlap. First device write is a software timing proxy. |
| Wake and speech | Upstream ONNX fixtures exercised real wake inference. Synthetic Hey Rover prototype with three frames missed 1/6 and falsely activated on 2/43. Earlier Windows Whisper took about 420 ms. | Consented Nepali-accented recordings, false wakes/hour and tiny.en/base.en vocabulary benefit. Use temporary Hey Jarvis testing. |
| Voice resource budget | Linux x86-64 WAV replay, two logical CPUs, one CPU load worker, Alexa test wake, Whisper tiny.en, Piper and offline rules. Three turns. Median last voiced frame to WAV handoff 2.84 s, cold turn 6.68 s, peak process RSS 570 MiB, RSS fell 103 MiB after release. Piper synthesis was the largest median stage at 1.06 s. A later offline replay cold handoff improved from 5.26 s to 2.91 s. Mocked two-sentence replay at 500/650/800 ms gave first WAV medians of 2.58/2.45/2.45 s and simulated finish of 7.53/7.36/7.18 s. | The host cgroup was 8 GiB. The 1,536 MiB run, live cloud, physical audio and Pi measurements remain pending. |
| Linux and Pi | Ubuntu launcher and regression tests use desktop CI. Groq SDK dependencies resolved for Linux ARM64. | All native Pi execution, audio devices, shared workload, OLED/vision/sensors and real controller safety. |

Next, measure live turns and wake accuracy, then profile RAM, CPU and temperature
with teammate workloads. Disconnect motors before physical integration. See
[tests](docs/TESTING.md), [safety](docs/ARCHITECTURE.md) and [history](CHANGELOG.md).
