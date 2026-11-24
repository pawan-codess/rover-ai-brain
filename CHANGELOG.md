# Release notes

## Integration preparation

- Added a Bash launcher and a shared diagnostic command index with compatible legacy entry points.
- Moved model stream reading/playback into its own module and tagged the working Windows baseline.

## Windows voice checkpoint — 2026-11-24

PRs #5–10 are integrated into main. The consolidation also streamlines the testing guide and removes duplicate conversation-exit state resets.
- PR #5: Windows launcher, Whisper/Piper setup and voice smoke checks.
- PR #6: male Ryan voice, live diagnostics, separate speech-start and endpoint waits, streamed replies and expression states.
- PR #7: bounded cloud recovery, cooldowns, concurrent network reading/playback, shorter replies.
- PR #8: Groq routing, multi-turn reminders, empty transcript recovery, custom wake training prototype (not deployed).
- PR #9: cloud preflight, wake recording/calibration, vocabulary comparison, spoken fact confirmation.
- PR #10: official Groq SDK, selectable GPT-OSS 120B and redacted error diagnostics; laptop authenticated streaming and user voice test succeeded.

## Earlier foundation
- Offline memory/reminders, Nepal time, per-profile history, optional cloud/local inference, audio pipeline and teammate events.
- Modular package, simulator and browser demo, Ruff/coverage gates, vectorized audio processing and batched SQLite writes.

On Linux x86-64, the earlier optimization (`8863d24` to `7e4714a`) reduced energy VAD from 82.95 to 4.85 µs/frame, median offline replies from 1111.00 to 82.64 µs, and kernel-accounted writes from 3,284,992 to 888,832 bytes with 200 rows retained. These are host measurements.

See [current context](PROJECT_STATUS.md) for active decisions and remaining work; PRs preserve detailed implementation history.
