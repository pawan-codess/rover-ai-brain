# Architecture and integration

Run deterministic intents first, then the local LLM (llama-server on this machine), then offline rules. Groq and Gemini are optional alternatives or backups. Providers cool down independently. The first local phrase has a 30-second default budget (`ROVER_LOCAL_TIMEOUT`); the first cloud phrase has 4.8 seconds. Stream reading overlaps playback and preserves spoken text on interruption. Cloud providers receive recent messages, the user’s name, saved facts and next reminders, and may consume quota. The prompt says replies are spoken and the model cannot save or move anything. Keep the browser-speech demo on loopback. It checks Host and a request token.

Voice defaults are Whisper tiny.en CPU INT8, Piper Ryan medium and adaptive VAD. Initial speech wait is 3 s and endpoint wait 800 ms. Empty transcripts get one retry. The mic pauses during playback, then follow-up begins. Renaming Rover leaves the wake model in place.

`rover/config.py` defines timezone, history, database and timeouts. SQLite stores
UTC timestamps and defaults to Nepal UTC+05:45. Turn rows commit together.
WAL NORMAL can lose recent commits on power loss. Zero retention disables future
history writes. Protect the unencrypted database and backups. Forgetting a fact
keeps prior turns. Credential filtering is heuristic.

Keep Brain, SQLite and audio on one worker. Send consented IDs and events
`UserRecognized(id_or_none)`, `GestureDetected("wave")` or `TouchDetected()`
through `pipeline.post_event`. Coalesce recognition and retry the latest event
if full. Face matching selects profiles. Guests have no stored facts, history
or reminders. Profile changes discard capture. Confirm spoken facts. Missed
daily reminders deliver once. Use a reliable alarm for critical schedules.

Queue slow OLED work from `on_state`. Expressions and errors are display-only.
Only exact normalized commands request allowlisted movement. Never execute
LLM output. The independent controller enforces obstacle, edge, fall and motor
limits. Keep a physical emergency stop. Controller acceptance confirms receipt.
Stop event producers and controller, then release audio and close SQLite on its owner thread.
