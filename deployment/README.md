# Raspberry Pi deployment

Use Raspberry Pi OS 64-bit on a Pi 4 with 4 GB RAM. Target validation is pending.

1. Clone the private repository. Use Python 3.11 and `python install.py`. Run the text CLI first.
2. Install eSpeak and PortAudio system packages, for example `sudo apt install espeak libportaudio2` on a compatible Debian-based image.
3. Use `python install.py --voice --wake-assets` after confirming ARM64 wheel availability. Keep the desktop Silero profile off the Pi. Provide a small local Vosk model and run `python voice_cli.py --vosk-model /absolute/path/to/model`.
4. Verify a known WAV, a wake-positive and wake-negative clip, then a real microphone and speaker with the motors disconnected.
5. If testing local LLM inference, start `llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8080 -c 2048 -t 2`. Choose context capacity to fit retained history and model resources. Repeat the benchmark with vision processing active and record both Python and server RSS.
6. Test the independent safety controller and its interlocks before connecting the brain’s movement requests. Use the [teammate guide](../docs/teammate-integration.md) for queue ownership and shutdown.
