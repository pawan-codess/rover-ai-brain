# ROVER — project context and handoff

Updated 2026-11-24. Read this first when resuming development.

## Goal and constraints
Member 3 owns the AI brain of a tabletop companion robot. Target: Raspberry Pi 4 (4 GB), shared with vision, OLED, sensors and motor control. Windows is the current development/test host. Keep the Python core standard-library-only, audio/cloud dependencies optional, and local LLM disabled by default. Prefer measured improvements to new features.

## Current working checkpoint
The user successfully conversed with Rover on Windows using Groq GPT-OSS 120B after switching from urllib to the official Groq SDK. Authenticated model listing (11 models) and a short streamed completion passed; first text and total completion were 719 ms. User reported loving the subsequent voice interaction; no post-fix end-to-end timing log has been supplied. Earlier Gemini tests were intermittent (503/timeouts); it remains the backup. The exact cause of the old Groq 403 was not captured.

Latest tested code: `bab0bcb` on `feature/groq-sdk-transport` (PR #10). PRs #5–10 form a stacked chain from main; do not start new work from stale main before consolidation. Windows and Ubuntu CI passed on that code; Codex reported 136 passed / 3 skipped locally. Native Pi and integrated hardware remain unverified.

## Architecture and decisions
- Wake: openWakeWord; use **Hey Jarvis** via `-TestJarvis` until a validated **Hey Rover** ONNX is installed. The prototype is not shipped; synthetic evaluation with three consecutive frames missed 1/6 positives and falsely activated on 2/43 negatives. Real accented audio and false wakes/hour still need evaluation.
- Speech: faster-whisper tiny.en CPU INT8 (base.en comparison optional), adaptive VAD, 800 ms default endpoint, 3 s speech-start wait, one bounded empty-transcript retry. Piper Ryan medium male voice; half-duplex playback, follow-up starts after playback.
- Intelligence: local deterministic intents first; recommended Groq `openai/gpt-oss-120b`, Gemini backup, optional loopback llama.cpp, then offline rules. Cloud providers are opt-in with separate cooldowns, bounded recovery and concurrent stream reading/playback. Ordinary conversation should be short, relaxed and natural.
- Memory: local SQLite with per-profile history, explicit facts and reminders, Nepal UTC+05:45. Multi-turn reminder collection, correction/cancellation and spoken personal-fact confirmation; no unconfirmed draft persistence. Private vocabulary hints can assist name recognition.
- Integration: typed input events and state callbacks for OLED; only exact allowlisted user commands request motion. Independent controller enforces physical safety. Never execute LLM output.
- Diagnostics: wake, listening, transcript, provider, fallback, speech and measured latency. First device write is not acoustic onset.

## Resume on Windows
From repo root, with Python 3.11 virtualenv and installed voice models:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-groq.txt
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -CheckCloud -GroqModel openai/gpt-oss-120b
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Online -Cloud groq -BackupCloud gemini -GroqModel openai/gpt-oss-120b -TestJarvis -VerboseAudio -WakeBeep -FollowupSeconds 12
```
Enter keys privately; approve only intended quota usage. See [testing](docs/TESTING.md) for setup, private vocabulary, wake training and benchmarks.

## Next work (in order)
1. Consolidate stacked PRs into main; preserve the known-good checkpoint.
2. Measure actual Groq voice latency and reliability; test memory, reminders and follow-ups.
3. Collect consented real wake recordings; train/calibrate/evaluate Hey Rover before enabling it.
4. Compare tiny.en/base.en and vocabulary hints with Nepali-accented recordings; measure latency and accuracy.
5. Deploy to ARM64 Pi, profile RAM/CPU/temperature alongside teammate workloads, then integrate OLED and controller safely.

Update this file in place after meaningful milestones. Put historical changes in [CHANGELOG](CHANGELOG.md), operating instructions/evidence in [TESTING](docs/TESTING.md), and design/safety in [ARCHITECTURE](docs/ARCHITECTURE.md). Never commit keys, private recordings, databases, virtual environments or weights.
