# Project status

The conversational-brain-v2 branch includes the validated installer and HTTP integration from PR #2. The starting main commit was `47c79ac`, and PR #2 was based on `f4ade13`. Local baseline results on Python 3.12 were 23 passed and 1 skipped for main, and 24 passed and 5 skipped for the PR #2 branch. The original GitHub Actions run 45342208376 reported successful Ubuntu and Windows jobs.

| Task | Implemented and tested | Remaining work |
|---|---|---|
| 1. Configuration and Nepal time | Fixed-offset conversion, environment validation and date-boundary tests | Verify configuration on the target image |
| 2. Natural and recurring reminders | Time parser, recurrence, reminder migration, cancellation and restart tests | Check speaker notification in use |
| 3. Conversation history | Per-profile SQLite turns, bounded retention, clearing and restart tests | Decide deployment retention and filesystem protections |
| 4. Personal facts | Legacy migration, user isolation, updates, deletion and safe prompt tests | Validate recognition profile IDs with teammates |
| 5. Teammate interfaces | Event queue, state callbacks, allowlisted requests and simulator | Connect teammates’ modules and verify hardware interlocks |
| 6. Continuous conversation | Cloud cooldown, mock fallback and local streams, reminder follow-ups and mocked follow-up audio | Actual Gemini and llama.cpp inference, streaming latency and real device checks |
| 7. Personality, name and voice | Persisted name, preset and model tone instructions; validated eSpeak settings | Listen to voice settings on target speakers |
| 8. Audio and Whisper | Adaptive VAD, CPU INT8 Whisper adapter, split profiles and mocked capture errors | Live Vosk, Whisper and Piper; Silero speech data, accent quality and physical audio |
| 9. CLI | Serialized prompts, EOF, background reminders and help | Manual Windows terminal redraw and active typing |
| 10. Benchmark | WAV parser, pipeline timings, memory and JSON evidence labels | Repeat with real STT, local LLM and a loaded Raspberry Pi |

Linux x86-64 Python 3.11 verification includes real eSpeak NG synthesis, actual openWakeWord inference on upstream recorded samples, deterministic and mock tests, browser HTTP integration, and a controller simulation. See [model validation](docs/model-validation.md) and [benchmarks](docs/benchmark-results.md). Hardware verification and Pi performance remain open.

Local feature suite with eSpeak, openWakeWord and Silero enabled skipped Piper, Vosk and Whisper inference. Silero emitted an upstream importlib.resources deprecation warning.

`python -m pytest -q` on Linux/Python 3.11.17 with those assets: `64 passed, 3 skipped, 1 warning in 2.71s`.
