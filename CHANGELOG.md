# Release notes

- PRs #5–10 shipped Windows voice, Ryan Piper, Whisper, streamed playback,
  bounded cloud failover, Groq SDK, reminders, fact confirmation and wake tools.
  The earlier Windows user voice test succeeded.
- Integration added Linux launch, voice profiling and background speech model loading.
  Local inference was removed. Groq and Gemini can be ordered with offline fallback.
- PRs #17–18 added failure recovery, crisis and dosage replies, local privacy
  commands, and immediate cooldown and phrasing regressions.
- Readiness adds doctor, a systemd unit, held-out wake evaluation and factual
  robot identity.
- Phrase fixes: more crisis wordings, "p.m.", spoken durations, "set a reminder",
  list phrasings, everyday "my ... is" sentences and pre-recognition reminders.

Earlier Linux x86-64 optimization (`8863d24` to `7e4714a`) reduced energy VAD
from 82.95 to 4.85 µs/frame, offline replies from 1111 to 82.64 µs, and
kernel-accounted writes from 3,284,992 to 888,832 bytes with 200 rows retained.
See [current status](PROJECT_STATUS.md) for remaining checks.
