# Privacy and safety

- Recent conversation and relevant facts may be sent to Gemini when cloud mode is enabled. Model output cannot call tools or execute actions. Saved facts and style preferences are tagged as untrusted in the system prompt.
- The SQLite database is unencrypted. Stable profile IDs select history, personal facts, and reminders. Use OS permissions, trusted recognition, and consent to protect these records. Face recognition alone provides no secure authentication. History and facts have separate deletion commands. SQLite free pages, legacy tables, and backups can retain deleted content.
- Fact storage rejects common credential terms. This is a heuristic. Avoid placing secrets in any conversation. Keep private databases, model files, or recording fixtures outside Git.
- The browser demo binds to loopback, validates the Host header, and requires a per-process request token for chat. It serves temporary data. The local model URL is configured for loopback. Keep llama.cpp bound to loopback.
- The brain recognizes exact motion phrases after deterministic alias normalization. Requests are limited to the allowlist. Never bypass controller safety interlocks. Verbal stop is a convenience command. Use an independent physical emergency stop. Simulation verifies software behavior only.
