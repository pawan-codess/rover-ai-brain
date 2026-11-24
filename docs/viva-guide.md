# Viva guide

**Describe one turn.** A wake word or teammate event opens bounded microphone capture. Adaptive frame energy detects activity and trailing silence. STT converts PCM into text. The brain handles deterministic requests or asks a configured model. The voice pipeline pauses the microphone during processing and playback, then briefly listens again.

**How are a reminder and conversation different?** Reminder deadlines are UTC epoch values. The parser converts local clock requests using the configured fixed timezone offset. Daily reminders advance to the first future scheduled occurrence after acknowledgement. User/model messages are bounded SQLite pairs. Personal facts are separate key/value records.

**What happens when the internet fails?** After errors Gemini gives way to configured loopback inference. Three consecutive cloud failures trigger a 60-second cooldown. Offline rules still support small talk, memory, reminders, and time. Deterministic controls remain independent of model responses.

**Why keep three STT candidates?** A small Vosk model gives the Pi team a starting point. Faster-whisper allows testing tiny.en and base.en against the original proposal with CPU INT8 and explicit local model files. Compare recognition quality, latency, and memory with camera and vision running on target hardware.

**What can be demonstrated today?** Demonstrate persistence, natural reminders, the browser demo and the controller simulator. Show the exact test results and distinguish recorded-audio backend inference from live devices. See the validation and benchmark documents for measured host evidence.

**What did AI assist with?** Codex assisted with repository changes, tests, documentation, and verification. Describe your own design decisions, review, integration, and experiment results according to your university’s disclosure rules.
