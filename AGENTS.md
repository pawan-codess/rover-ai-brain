# Read this first, every session
## Project
ROVER (RoboCompanion) is a low-cost tabletop companion robot on a Raspberry Pi 4 (4 GB) shared with vision, OLED display, sensors and motor control. This repo is Member 3 only, the "AI brain": wake word, speech-to-text, LLM conversation, text-to-speech, memory, reminders and command execution. Other members own vision/face tracking, motors/sensors, display and hardware; they connect through rover/interfaces.py (events in, allowlisted action requests out).
## Fixed decisions (do not revisit)
- LLM: a fine-tuned small model (LFM2.5-1.2B or Qwen3-0.6B, chosen by test) served by llama-server on the same machine (provider `local`). Groq and Gemini remain optional, then offline rules.
- Speech recognition (faster-whisper tiny.en) and voice (Piper, male Ryan voice) run locally. Target wake phrase is "Hey Rover" (needs real recordings; "Hey Jarvis" is testing only, never a silent fallback).
- Safety: LLM output is never executed. Motion happens only through exact allowlisted phrases to an independent controller.
- The core stays standard-library only; heavy dependencies are optional and lazy-loaded. Time is Nepal UTC+05:45.
- Keep it minimal: no features that were not asked for. Docs stay under about 2,000 words with exactly one verified-vs-unverified table.
## The owner
Not a programmer: write reports in plain language. No deadline. Develops on a Windows laptop (PowerShell launcher); Raspberry Pi 4 (4 GB) now available.
## Working rules
- One branch per task, small commits, open a pull request.
- You may merge your own pull request into main only when (a) both CI jobs are green, (b) pytest passes and the conversation snapshot is unchanged unless the task says replies change, and (c) you first tagged the current main as pre-<task>-<date> and pushed the tag. Use a normal merge commit. Never force-push, rewrite history or delete branches. If anything is red or uncertain, do not merge; report instead.
- The reviewer checks main afterwards by downloading its ZIP. Rollback is an owner operation that resets main to the pre-task tag.
- Both GitHub CI jobs (ubuntu and windows) must be green before you report. Local tests alone are not enough.
- Run pytest and ruff. tests/conversation_snapshot.json must stay identical unless the task says replies change.
- Never claim anything is verified unless you ran it. Label mocks and emulated numbers. No secrets, recordings, databases or model weights in the repo.
- After every task, update PROJECT_STATUS.md Latest change with the date, tasks done, pytest passed/skipped, coverage, non-test code lines, test lines, Markdown words, Ubuntu and Windows status on main, last merge commit, and one sentence on what remains unverified. Name the verified main commit when a newer merge is pending. Keep Queued work directly below it.
- Final report: branch, commit hash, PR link, push confirmation, GitHub CI status, pytest/ruff/coverage output, code lines and doc words before and after, verified vs unverified, deviations, remaining risks.
## History
Windows voice, Groq SDK and cloud failover shipped in PRs 5–10. PR #13 added the Linux launcher and voice profiler. See PROJECT_STATUS.md and CHANGELOG.md for results.
