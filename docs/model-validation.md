# Installation and verification

Use Python 3.11. The tested x86-64 Linux voice installation resolved `openwakeword 0.6.0`, `tflite-runtime 2.14.0`, Vosk, ONNX Runtime, and sounddevice. Python 3.12 failed to resolve the Linux TFLite dependency. Check architecture-specific wheels before installation on ARM64.

| Profile | Requirements file | Installer flag |
|---|---|---|
| Standard-library runtime plus pytest for tests | none | no flag |
| Voice input and wake word | `requirements-voice.txt` | `--voice` |
| faster-whisper CPU | `requirements-whisper.txt` | `--whisper` |
| Piper | `requirements-piper.txt` | `--piper` |
| Desktop Silero with PyTorch | `requirements-desktop-vad.txt` | `--desktop-vad` |

Use `python install.py --voice --wake-assets` for an explicit wake asset download. For Piper and Whisper use local model files. The Whisper model directory must contain `model.bin`, `config.json`, and `tokenizer.json`. The optional Piper and Whisper packages installed with a clean `pip check` on x86-64 Python 3.11. Live synthesis and recognition still require weights. The desktop Silero dependency resolves to PyTorch even with ONNX enabled. Use an appropriate CPU build for your desktop. The verified installation used torch and torchaudio 2.7.1+cpu from the PyTorch CPU wheel index.

```sh
python verify_models.py
python verify_models.py --wake-model /path/to/wake.onnx --wake-wav positive.wav --negative-wav negative.wav
python verify_models.py --vosk-model /path/to/vosk --speech-wav speech.wav
python verify_models.py --whisper-model /path/to/tiny.en --speech-wav speech.wav
python verify_models.py --piper-model /path/to/voice.onnx
python verify_models.py --silero
python verify_models.py --local-port 8080
```

Live pytest checks use explicit environment variables. Set `ROVER_PIPER_MODEL` for Piper, `ROVER_TEST_SILERO=1` for Silero, and `ROVER_VOSK_MODEL` or `ROVER_WHISPER_MODEL` with `ROVER_SPEECH_WAV` and `ROVER_EXPECTED_WORD` for STT. Set `ROVER_WAKE_MODEL` and `ROVER_WAKE_WAV` for wake inference. Use `python -m pytest -q -rs` to see skip reasons.

## Evidence and remaining checks

Real eSpeak NG 1.52.0 synthesis generated a 54,512-byte WAV in 0.0153 s on Linux x86-64. The openWakeWord Hey Mycroft ONNX model matched three frames of the upstream positive sample and zero frames of the upstream Alexa negative sample. These are software smoke tests on recordings. The hardware simulator and provider mocks are separate tests. Vosk and Whisper weights could not be fetched through their original hosts here. The Piper voice download and the llama.cpp benchmark model download returned HTTP 403. Silero ran the actual packaged ONNX model on ten 80 ms silence frames with zero speech frames detected. Speech detection accuracy still needs recorded and live testing. No Gemini request was made.

## Laptop walkthrough

1. Run `python rover.py`. Save a fact, set a reminder using two turns, set a daily reminder and change the robot name and personality. Restart and recall the fact. Ask a configured model about the prior exchange, then clear history and recall the fact again.
2. Run `python sim_demo.py`. Observe Alex’s greeting, the next profile’s generic greeting, listening/thinking/speaking, and rejected then accepted requests. Repeat with the team’s callback producer before connecting hardware.
3. Run voice mode with local assets. Wake once, speak, then ask another question within eight seconds. Wait past the window and check wake behavior. Say `goodbye` to close the session. Check audio on disconnection and reconnection.
4. With a local server and separately authorized cloud credentials, run with `--online --local`. Disconnect external networking and confirm local fallback. Stop the local server and try offline conversation and reminders.
5. Run `python demo.py`, open `http://127.0.0.1:8765`, and test memory, reminders, rejected movement, and optional browser speech.
