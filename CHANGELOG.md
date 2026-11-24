# Changelog

## Initial prototype
- Offline text CLI, explicit SQLite memory and optional Gemini adapter.
- Five unit tests for core behavior.

## Voice orchestration prototype
- Add bounded voice state machine and injectable backend interfaces.
- Add five synthetic audio tests.

## Audio backend integration
- Optional Vosk, eSpeak, openWakeWord and sounddevice adapters.
- Voice CLI and two additional tests; real eSpeak synthesis tested.

## Companion capabilities
- Add persistent reminder commands, personality presets and safety-controller request interface.
- Adjust wake model identifier and preserve user-first LLM history.

## Runtime and deployment
- Poll due reminders during idle input and audio states.
- Add optional localhost inference provider and tests.
- Add Raspberry Pi deployment and verification guide.

## Verification and preliminary audit
- Add command aliases and input/output safeguards.
- Add actual backend checks, measured host benchmarks and technical documentation.
