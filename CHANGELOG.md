# Release notes

- The LLM is now local: a `local` llama-server provider and a Qwen3-0.6B
  fine-tuning kit. Groq and Gemini are optional.
- PRs #5–10 shipped Windows voice, Ryan Piper, Whisper, streamed playback,
  bounded cloud failover, Groq SDK, reminders, fact confirmation and wake tools.
  The earlier Windows user voice test succeeded.
- Integration added Linux launch, voice profiling and background speech model loading.
  Local inference was removed. Groq and Gemini can be ordered with offline fallback.
- PRs #17–18 added failure recovery, crisis and dosage replies, local privacy
  commands, and immediate cooldown and phrasing regressions.
- Readiness adds doctor, a systemd unit, held-out wake evaluation and factual
  robot identity.
- Pi OS: Raspberry Pi OS Lite 64-bit with Python 3.13; wake package installs
  without its unused TFLite dependency.
- December 2026: phrase and reminder fixes, clearer offline replies, fuller cloud
  context, tolerant offline wording, speech-friendly reminders, longer speech
  pre-roll and a PowerShell Hey Rover guide.

Earlier Linux x86-64 optimization (`8863d24` to `7e4714a`) reduced energy VAD
from 82.95 to 4.85 µs/frame, offline replies from 1111 to 82.64 µs, and
kernel-accounted writes from 3,284,992 to 888,832 bytes with 200 rows retained.
See [current status](PROJECT_STATUS.md) for remaining checks.
