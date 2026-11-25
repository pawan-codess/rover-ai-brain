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
`./rover-voice.sh --test-jarvis`.
Use `--help` for setup/provider options and `--voice-help` for devices,
wake threshold, endpoint, and vocabulary. For a validated custom model,
drop `--test-jarvis` and use `--wake-model PATH` or the default ONNX path.

Assets live under `~/.local/share/ROVER/models`; wake feature assets are in the
virtual environment. Keep models, credentials, recordings and databases private.
Leave desktop Silero off the shared Pi. Install `requirements-vosk.txt` separately to try Vosk via
`.venv/bin/python voice_cli.py --vosk-model DIR --wake-model hey_jarvis`.
Check [status](../PROJECT_STATUS.md) and [controller safety](../docs/ARCHITECTURE.md)
before connecting motors.

## Run as a service

The unit has not been tested on a real Raspberry Pi. On Raspberry Pi OS, install
the packages above, then run from the downloaded repository:

```sh
sudo useradd --system --user-group --create-home --home-dir /var/lib/rover rover
sudo install -d -o rover -g rover /opt/rover
sudo cp -a . /opt/rover/
sudo chown -R rover:rover /opt/rover
cd /opt/rover
sudo -u rover -H python3.11 install.py
sudo -u rover -H .venv/bin/python -m tools.voice_launcher --setup --test-jarvis
sudo -u rover -H .venv/bin/python -m pip install -r requirements-groq.txt
sudo test -f /etc/rover.env || sudo install -o root -g root -m 600 /dev/null /etc/rover.env
sudo chown root:root /etc/rover.env
sudo chmod 600 /etc/rover.env
sudoedit /etc/rover.env
sudo install -m 644 deployment/rover.service /etc/systemd/system/rover.service
sudo systemctl daemon-reload
sudo systemctl enable --now rover.service
sudo journalctl -u rover.service -f
```

In `/etc/rover.env`, use `NAME=value` lines for `ROVER_CLOUD_PROVIDER`,
`ROVER_CLOUD_SECONDARY` and their keys and model settings. Keep keys private.
Leave keys out for offline replies. Install the accepted wake model in the
service user's model directory first. For explicit Jarvis testing only, set
`ROVER_WAKE_MODEL=hey_jarvis` in the service environment. Restart with
`sudo systemctl restart rover.service` after changes. The unit keeps the
database under `/var/lib/rover`.
