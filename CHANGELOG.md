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

## Conversational brain v2

- Use Nepal time by default and support natural and recurring reminders.
- Persist bounded, isolated history and personal facts with legacy SQLite migration.
- Add teammate events, display state callbacks, and a fail-closed controller simulator.
- Add opt-in cloud and local fallback, a cloud circuit breaker, local voice streaming, and follow-up listening.
- Persist identity and personality, separate speech settings and audio dependencies, and offer local faster-whisper.
- Serialize CLI prompts, expose help, add WAV benchmarking, and record model and integration evidence.
