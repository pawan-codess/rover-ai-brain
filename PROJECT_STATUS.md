# ROVER project context

Member 3 owns the AI brain for a shared Raspberry Pi 4 (4 GB). Windows is the current voice test host. Keep the core standard-library-only, audio and cloud dependencies optional, with Groq and Gemini followed by offline replies.

The recoverable Windows Groq SDK baseline is tagged `rover-windows-groq-checkpoint-20261124` at `5bd6a5e`. Use the [Windows command](README.md#start-rover-on-windows) or [Linux deployment guide](deployment/README.md). Preserve ordinary conversation, reminder/fact confirmation, provider deadlines and the independent physical safety boundary.

## Latest change

PR #13 merged lazy speech models and WAV profiling with both CI jobs green. The rollback tag is `pre-pr13`. The repository now documents when an assistant may merge and how the owner reviews and rolls back.

## Verification status

| Area | Verified | Still unverified |
|---|---|---|
| Windows voice | User successfully conversed using Whisper, Piper and Groq GPT-OSS 120B. SDK listed 11 models and streamed a short reply in 719 ms, including first text. | Post-fix end-to-end latency and reliability across repeated turns. The old urllib 403 cause was uncaptured. |
| Failover and playback | Regression tests cover timeouts, fallback, concurrent text reading/playback and spoken-prefix persistence. Earlier Windows Gemini testing had two 503s and two timeouts in eight turns, 1.36–4.25 s first text and about 6.1 s to fallback. | Current live Gemini backup and physical playback overlap. First device write is a software timing proxy. |
| Wake and speech | Upstream ONNX fixtures exercised real wake inference. Synthetic Hey Rover prototype with three frames missed 1/6 and falsely activated on 2/43. Earlier Windows Whisper took about 420 ms. | Consented Nepali-accented recordings, false wakes/hour and tiny.en/base.en vocabulary benefit. Use temporary Hey Jarvis testing. |
| Voice resource budget | Linux x86-64 WAV replay, two logical CPUs, one CPU load worker, Alexa test wake, Whisper tiny.en, Piper and offline rules. Three turns. Median last voiced frame to WAV handoff 2.84 s, cold turn 6.68 s, peak process RSS 570 MiB, RSS fell 103 MiB after release. Piper synthesis was the largest median stage at 1.06 s. | The host cgroup was 8 GiB. The 1,536 MiB run, live cloud, physical audio and Pi measurements remain pending. |
| Linux and Pi | Ubuntu launcher and regression tests use desktop CI. Groq SDK dependencies resolved for Linux ARM64. | All native Pi execution, audio devices, shared workload, OLED/vision/sensors and real controller safety. |

Next, measure real voice turns and wake accuracy, then profile RAM, CPU and temperature on the Pi with teammate workloads. Test with motors disconnected before physical integration. Record new evidence here. See [testing procedures](docs/TESTING.md), [safety contracts](docs/ARCHITECTURE.md) and [milestones](CHANGELOG.md).
