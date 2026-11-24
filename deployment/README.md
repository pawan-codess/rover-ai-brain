# Raspberry Pi 4

Use Raspberry Pi OS 64-bit and Python 3.11. Check ARM64 wheels and install `espeak` and
`libportaudio2` with apt. Run the [voice installer](../docs/TESTING.md) and start with a small Vosk
model. Leave desktop Silero off the shared Pi.

```sh
.venv/bin/python voice_cli.py --vosk-model /path/to/vosk
llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8080 -c 2048 -t 2
```

Use `--whisper-model DIR` for local Whisper (`model.bin`, `config.json`, `tokenizer.json`), or
`--piper-model VOICE.onnx` with the adjacent `.onnx.json`. Set `--espeak-voice` and
`--espeak-rate` for eSpeak. Verify audio with motors disconnected. Run the
[measurements](../docs/TESTING.md#host-measurements) with teammate workloads active and check the
[independent safety controller](../docs/ARCHITECTURE.md) before connecting motion.
