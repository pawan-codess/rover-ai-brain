# Raspberry Pi deployment (unverified on hardware)
Target Raspberry Pi 4, 4 GB, Raspberry Pi OS 64-bit. Use Python 3.11 where supported; check Python and ARM64 wheel compatibility before installing voice packages.

1. Clone the private repository using your authorized GitHub account.
2. Create a virtual environment: python3 -m venv .venv ; source .venv/bin/activate
3. Install pytest and run python -m pytest -q.
4. For voice: install system packages espeak and libportaudio2, then pip install -r requirements-voice.txt. Download a small Vosk English model and openWakeWord model assets as described in README.
5. Run python voice_cli.py --vosk-model /absolute/path/to/vosk-model. Test microphone and speaker with motors disconnected.
6. Optional: build llama.cpp from its official repository for ARM64. Obtain a legally usable small instruct GGUF (e.g. Qwen2.5 0.5B Q4). Run llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8080 -c 512 -t 2. Then python rover.py --local (or voice_cli.py --local with model arguments).
7. Never expose the local server to the network. Use cloud or rule-based mode if CPU/RAM contention is excessive. Run the Pi with vision active during resource tests.

## Verification gate
- Run unit suite and check audio devices and package imports.
- Test eSpeak synthesis, real Vosk transcription of a known WAV, and a known wake-word recording plus negative examples.
- For llama-server, call its local chat endpoint with a test prompt; verify a meaningful answer, record model filename, context, elapsed time, CPU/RAM and response tokens.
- Measure complete interaction latency with vision active. Check missed/false wake events, reminder delivery and stop-controller safety.
- No actual Pi results are available yet. Do not enable motion until the robotics team verifies its safety controller.
