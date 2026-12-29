# ROVER AI Brain

Rover is the AI brain for a shared Raspberry Pi 4. See [project status](PROJECT_STATUS.md).

## Start Rover on Windows

Rover's LLM runs on the same machine. Start it first (see [local model](training/README.md);
before training, `-hf ggml-org/Qwen3-0.6B-GGUF` runs the untuned model):

```powershell
llama-server -m rover-q4.gguf -c 2048 --reasoning-budget 0 --port 8080
```

Then, from the configured repository in a second PowerShell window:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Online -Cloud local -TestJarvis -VerboseAudio -WakeBeep -FollowupSeconds 12
```

`-Online` turns the model on; with `local` it needs no key or internet. Groq and
Gemini remain optional. Use explicit **Hey Jarvis** testing until Hey Rover
is validated. Stop with Ctrl+C. See [setup](docs/TESTING.md).

## Privacy

Rover processes microphone audio locally. With the local model, text stays on
this machine too. If you choose Groq or Gemini (also as backup), no audio is sent,
but requests carry the current text (the transcript in voice mode), the last ten
exchanges, the recognized user’s name and up to 15 saved facts, their next five
reminders, the robot’s style settings, and local date and time. Guests send none
of their own data. The local database is unencrypted. Ask “what do you store about
me”, “export my data”, or “delete everything”. Export creates a local JSON copy.
Deletion requires “confirm delete everything” and removes the active profile’s
database records. Exports, backups and provider copies are separate.

## Other entry points

```sh
python install.py
python rover.py
python sim_demo.py
python demo.py
```

Use Python 3.11 or newer and the virtual environment. The browser demo opens at
`http://127.0.0.1:8765`.

- [Testing](docs/TESTING.md) · [Architecture](docs/ARCHITECTURE.md)
- [Pi deployment](deployment/README.md) · [Viva](docs/VIVA.md)
