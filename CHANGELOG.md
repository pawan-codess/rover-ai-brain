# Release notes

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

See [current context](PROJECT_STATUS.md) for active decisions and remaining work; PRs preserve detailed implementation history.
