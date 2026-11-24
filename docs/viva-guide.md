# ROVER AI brain: viva guide

## Architecture
Microphone -> wake detector -> energy VAD -> buffered PCM -> STT -> Brain -> deterministic commands or LLM -> TTS. SQLite stores explicit memory and reminders. The voice pipeline serializes listening, transcription, thinking and speaking. Local and cloud model providers are optional.

## Questions
**Why Raspberry Pi 4?** Affordable shared edge computer. CPU and RAM are limited, so cloud inference and local deterministic commands reduce load. Actual target performance still needs measurement.

**How is memory different from conversation history?** History is a bounded in-memory list of user/model turns. SQLite persists explicit key/value facts and reminders. Facts are not automatically inserted into LLM prompts.

**How is motion controlled?** Only an allowlisted command can request a controller action. The independent controller must validate safety at execution time. No actual motor controller exists in this repository.

**How does VAD work?** The current detector compares frame energy against a threshold. It is lightweight but not a learned speech classifier.

**What happens offline?** Time, explicit memory, reminders and permitted commands work without cloud access. Optional llama.cpp can serve local conversations once installed.

**What is verified?** Twenty-two local tests passed; real eSpeak WAV output was generated on Linux x86_64. Vosk, wake models, cloud/local inference, microphone playback and Pi performance are not verified. Mock tests are not hardware evidence.

**How to demonstrate?** Run the text CLI and demonstrate remember/recall, reminders and disconnected-motion refusal. Use verify_models.py for backend checks after installing models. Disclose AI assistance accurately according to university policy.
