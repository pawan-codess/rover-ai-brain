# Project status

Initial prototype: offline text CLI, SQLite explicit memory, bounded conversation history, optional Gemini HTTP adapter, network failure fallback, movement refusal without hardware. Local execution on Python 3.13.5: 5 pytest tests passed; offline CLI demonstrated. Live Gemini, Windows, ARM64 and Raspberry Pi not verified. No physical hardware connected. Next milestone: modular voice pipeline and simulated audio tests; then reminders, state machine and hardware integration interfaces. CI configuration included; remote CI outcome not yet verified.

Voice milestone: stateful half-duplex orchestration, bounded utterance capture, baseline energy detector, injectable wake/STT/TTS and state reset. Five new tests passed locally with synthetic audio and mock backends. Existing suite was not rerun in this session. Real wake model, STT/TTS engines, audio device integration and Pi validation pending. Remote CI unverified.
