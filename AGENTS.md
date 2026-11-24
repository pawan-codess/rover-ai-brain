# Development instructions

Member 3 owns voice AI, conversation, memory and validated commands. Target Raspberry Pi 4 4GB; cloud-first with offline fallback. Keep dependencies lightweight and modules independently testable. Never bypass physical safety controls, execute arbitrary generated code, or commit credentials, recordings or databases. Run tests before commits; preserve existing work; push verified changes without force. Record actual test results and blockers in PROJECT_STATUS.md. Next: audio interfaces, STT/TTS, wake word/VAD, reminders, safety-gated command adapter, optional local LLM, Pi benchmarks. No hardware or paid API claims without actual verification.

Current priority: execute actual backend checks on compatible hardware and record evidence; never count simulated tests as live model inference.
