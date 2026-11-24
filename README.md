# ROVER AI Brain

Early Member 3 prototype for a Raspberry Pi tabletop companion. Python 3.11+; no runtime third-party packages.

Run `python rover.py` for offline text mode. Commands: `time`, `remember color = blue`, `recall color`, `forget color`, `quit`. Hardware requests do not actuate motors. Do not enter sensitive information into memory; SQLite is not encrypted.

Optional online mode: set GEMINI_API_KEY and ROVER_MODEL (a supported model name) in your environment, then run `python rover.py --online`. Live API integration is not tested and may incur charges. Text conversation is sent to the provider.

Tests: install pytest, then run `python -m pytest -q`.

Voice, wake word, VAD, reminders, local inference and physical integration are pending. See PROJECT_STATUS.md.

Voice orchestration prototype: `voice.VoicePipeline` accepts 80 ms, 16 kHz mono PCM16 frames with injectable wake, STT and TTS backends. The default energy detector is a baseline, not a trained VAD. Real audio adapters and microphone integration remain pending. Five synthetic-audio tests were executed successfully.

## Optional voice mode (experimental)
Use Python 3.11, install requirements-voice.txt and eSpeak plus PortAudio (Debian/Pi OS: espeak and libportaudio2). Obtain a small English model from https://alphacephei.com/vosk/models and extract it. Download openWakeWord assets with `python -c "from openwakeword.utils import download_models; download_models()"`. Run `python voice_cli.py --vosk-model /path/to/model` and say Hey Jarvis, pause, then speak. For custom wake model pass --wake-model /path/to/model.onnx. Online mode is opt-in. Real microphone, Vosk and wake model have not yet been verified. eSpeak is an intentionally lightweight fallback; Piper remains a possible upgrade. Use --espeak with the executable path if necessary. Dependencies have not been installed or resolved on target hardware yet.

## Companion commands
Try `remind me in 2 minutes to study`, `list reminders`, `cancel reminder 1`, `personality playful`, `look left` or `stop moving`. Reminders persist in SQLite and the text CLI checks due reminders before each input prompt; it does not yet notify while blocked on input or in voice mode. Personality applies to the Gemini prompt. A controller adapter must enforce safety atomically; no physical controller is supplied. The wake model default uses the `hey_jarvis` identifier; live model loading still requires verification.

## Runtime improvements
Text reminders are polled every 250 ms while waiting for input. Voice reminders are delivered at idle frame boundaries, with capture paused during playback. Both may be delayed by an active conversation or unavailable audio. Failed delivery is not acknowledged. Optional local inference: start a compatible llama.cpp server bound to loopback and use `python rover.py --local` or `python voice_cli.py --local --vosk-model PATH`. The adapter is tested with mocked responses; actual model inference is not verified. See deployment/README.md for Pi instructions.

## Verification and documentation
Run `python verify_models.py` for real eSpeak generation and offline command timing. Optional `--vosk-model PATH --speech-wav FILE`, `--wake-model MODEL --wake-wav FILE --negative-wav FILE`, `--local-port 8080` and explicit `--cloud` exercise actual backends when installed. Use only consented audio and review outputs manually; a successful call does not prove accuracy. See docs/architecture-decisions.md, docs/security-review.md, docs/benchmark-results.md and docs/viva-guide.md.

## Experimental neural voice and reviewer demo
Install requirements-neural.txt in a compatible environment, download a licensed Piper voice with its JSON configuration, and use voice_cli.py --vosk-model PATH --piper-model VOICE.onnx --silero. Piper and Silero adapters are optional and not yet live-tested. Start the offline browser demo with python demo.py and open http://127.0.0.1:8765. Demo memory is temporary, and browser speech is not Piper. Natural memory phrases include 'Remember my name is Alex' and 'What is my name?'. Offline lexical retrieval matches saved keys; no stored facts are automatically sent to cloud providers.

## Automated installation
Run `python install.py` for core tests and demo, or `python install.py --neural --wake-assets` for optional audio packages. See [model validation](docs/model-validation.md) for live test configuration. Model files and OS audio dependencies remain separate prerequisites.

Medication reminders are convenience features. Use a medically reliable alarm for critical schedules and consult a clinician for medical advice.
