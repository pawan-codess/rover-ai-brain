# Architecture and integration

The brain handles deterministic commands before inference. Cloud is opt-in: Groq (official SDK) and Gemini can be configured in either order, with independent cooldowns and bounded recovery. The recommended laptop checkpoint uses GPT-OSS 120B with Gemini backup. Cloud services may incur charges and receive recent messages and relevant facts. The default first-phrase cloud budget is 4.8 seconds; provider-specific failures determine cooldown. Optional `--local` enables loopback llama.cpp, then offline rules handle failures. Local LLM is not required on the Pi. Bind model and demo servers to loopback. The demo checks Host and a request token, stores temporary data, and uses browser speech.

Store timestamps as UTC epoch seconds; display a fixed offset (Nepal +05:45). Settings live in
`rover/config.py`: `ROVER_DB`, `ROVER_UTC_OFFSET_MINUTES`, `ROVER_HISTORY_TURNS`,
`ROVER_HISTORY_RETENTION`, `ROVER_FOLLOWUP_SECONDS`, `ROVER_LOCAL_PORT`,
`ROVER_CLOUD_TIMEOUT`, and `ROVER_LOCAL_TIMEOUT`. Zero retention disables future disk history.
Each turn commits both rows together. WAL with synchronous NORMAL preserves consistency on supported
filesystems; recent commits can be lost on power failure.

SQLite is unencrypted. Protect files with OS permissions. Legacy rows and backups can retain deleted
content; forgetting a fact does not clear old conversation turns. The credential filter is heuristic.
Use consented stable IDs; face matches select profiles and provide no secure authentication.
Guests cannot access stored facts, history, or reminders. The default profile owns migrated records.
Missed daily reminders deliver once for the active profile before resuming. Medication reminders
are convenience features. Use a medically reliable alarm for critical schedules.

Keep `Brain`, SQLite, and audio on one worker. Coalesce recognition frames and send
`UserRecognized(id_or_none)`, `GestureDetected("wave")`, or `TouchDetected()` through
`pipeline.post_event`. Retry the latest stable event when the queue is full. Profile changes discard
partial capture. OLED receives `on_state` callbacks; queue slow display work. The pipeline pauses the
microphone for playback. Stop producers and the independent controller, release audio, and close
SQLite on its owner thread.

Only exact normalized user motion phrases can request allowlisted actions. LLM output is never
executed; facts and custom style are untrusted. The independent controller enforces obstacle, edge,
fall, motor and emergency-stop limits at execution. Acceptance confirms receipt. Keep a physical
emergency stop. The simulator exercises requests without actuating hardware.

Adaptive RMS estimates ambient noise and can misclassify steady noise or quiet speech. Vosk is the
small offline starting point. The proposal's Whisper option runs CPU INT8; compare tiny.en and base.en
for accuracy and resource use, including Nepali-accented speech. Voice inference streams complete phrases
and saves the delivered prefix if interrupted. The standard-library terminal can leave the input
prompt above an asynchronous reminder.

The voice state callback also reports happy or supportive expressions for explicit user mood
phrases, conversation ending, and errors. OLED consumers can map happy, sad, listening, thinking
and speaking to the existing expression names. Idle, ending and error have no controller action
and can use display-only treatments. The brain never sends a movement request from these states.


Voice cloud routing can opt into Groq and a second cloud service. Each service has its own
cooldown and receives the same bounded transcript and relevant facts. Local and deterministic
fallbacks still use the same conversation history. The trained wake phrase is separate from the
configurable conversational name. The [wake model installation](TESTING.md#hey-rover-training-and-installation)
describes the required ONNX path and temporary testing fallback.
