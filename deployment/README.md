# Raspberry Pi 4 deployment

Flash **Raspberry Pi OS Lite (64-bit)**, current release, with Wi-Fi and SSH
enabled in Imager. Lite saves memory; 64-bit is required. Without a microSD card,
most Pi 4 boards boot from a USB drive. Teammates share this OS, each module with
its own folder, virtual environment and service. Its Python 3.13 works. From the
repository root:

```bash
sudo apt-get install python3-venv libportaudio2 espeak
python3 install.py
./rover-voice.sh --setup --test-jarvis
./rover-voice.sh --inspect
./rover-voice.sh --online --cloud local --test-jarvis --verbose --wake-beep --followup-seconds 12
```

Start `llama-server` first ([local model](../training/README.md)). No key is
needed. Omit `--online` for rule-based replies only. Use `--voice-help`
for device/model options. Assets live in `~/.local/share/ROVER/models`. Keep
models, keys, WAVs and databases private. Leave desktop Silero off the Pi.
Install `requirements-vosk.txt` separately for `voice_cli.py --vosk-model DIR`.
See [safety](../docs/ARCHITECTURE.md) before connecting motors.

## Run as a service

The unit has not been tested on a real Raspberry Pi. On Raspberry Pi OS, install
the packages above, then run from the downloaded repository:

```sh
sudo useradd --system --user-group --create-home --home-dir /var/lib/rover rover
sudo install -d -o rover -g rover /opt/rover
sudo cp -a . /opt/rover/
sudo chown -R rover:rover /opt/rover
cd /opt/rover
sudo -u rover -H python3 install.py
sudo -u rover -H .venv/bin/python -m tools.voice_launcher --setup --test-jarvis
sudo test -f /etc/rover.env || sudo install -o root -g root -m 600 /dev/null /etc/rover.env
sudo chown root:root /etc/rover.env
sudo chmod 600 /etc/rover.env
sudoedit /etc/rover.env
sudo install -m 644 deployment/rover.service /etc/systemd/system/rover.service
sudo systemctl daemon-reload
sudo systemctl enable --now rover.service
sudo journalctl -u rover.service -f
```

In `/etc/rover.env`, set `ROVER_CLOUD_PROVIDER=local`. `llama-server` must run
separately; the unit does not start it. For optional Groq or Gemini, install
`requirements-groq.txt` and add their settings and keys privately. Install the accepted wake model in the
service user's model directory first. For explicit Jarvis testing only, set
`ROVER_WAKE_MODEL=hey_jarvis` in the service environment. Restart with
`sudo systemctl restart rover.service` after changes. The unit keeps the
database under `/var/lib/rover`.
