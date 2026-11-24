# Raspberry Pi 4 deployment

Use Raspberry Pi OS 64-bit (ARM64) and Python 3.11. From the repository root:

```bash
sudo apt-get install python3.11-venv libportaudio2 espeak
python3.11 install.py
./rover-voice.sh --setup --test-jarvis
.venv/bin/python -m pip install -r requirements-groq.txt
./rover-voice.sh --inspect
./rover-voice.sh --online --cloud groq --backup-cloud gemini --groq-model openai/gpt-oss-120b --test-jarvis --verbose --wake-beep --followup-seconds 12
```

The last command prompts for cloud keys privately. For offline use run
`./rover-voice.sh --test-jarvis`. Local LLM is opt-in via `--local`.
Use `--help` for setup/provider options and `--voice-help` for devices,
wake threshold, endpoint, and vocabulary. For a validated custom model,
drop `--test-jarvis` and use `--wake-model PATH` or the default ONNX path.

Assets live under `~/.local/share/ROVER/models`; wake feature assets are in the
virtual environment. Keep models, credentials, recordings and databases private.
Leave desktop Silero off the shared Pi. Vosk can be tested directly via
`.venv/bin/python voice_cli.py --vosk-model DIR --wake-model hey_jarvis`.
Check [status](../PROJECT_STATUS.md) and [controller safety](../docs/ARCHITECTURE.md)
before connecting motors.
