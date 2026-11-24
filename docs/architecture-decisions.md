# Architecture decisions
- Cloud-first: Pi 4 4 GB shares resources with vision, so cloud inference is optional and lightweight rules are the default. Local llama.cpp is optional; actual resource measurements pending.
- SQLite: low dependency persistent memory and reminders; single owning thread avoids cross-thread connection errors. Database is not encrypted.
- Vosk and eSpeak: offline speech candidates; eSpeak generation verified, Vosk not verified. Piper and Whisper remain alternatives if quality and resource measurements justify migration.
- openWakeWord: candidate for local wake activation; actual model load not verified. Energy VAD is an amplitude baseline and may misclassify background noise.
- Half duplex: avoid listening during speech. No full-duplex interruption guarantee.
- Deterministic command allowlist: no LLM outputs are executed. Physical movement requires independent safety controller enforcement. No controller connected.
- Benchmark tool: actual backend calls are opt-in, not simulated by the verification script. Human review of transcripts and wake hits is required.
