# ROVER AI Brain

Rover is the AI brain for a shared Raspberry Pi 4. See [project status](PROJECT_STATUS.md).

## Start Rover on Windows

From the configured repository in PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Online -Cloud groq -BackupCloud gemini -GroqModel openai/gpt-oss-120b -TestJarvis -VerboseAudio -WakeBeep -FollowupSeconds 12
```

Enter keys privately. Use explicit **Hey Jarvis** testing until Hey Rover
is validated. Stop with Ctrl+C. See [setup](docs/TESTING.md).

## Privacy

Rover processes microphone audio locally and sends no audio to Groq or Gemini.
Cloud requests carry the current text (the transcript in voice mode), the last
ten exchanges, the recognized user’s name and up to 15 saved facts, their next
five reminders, the robot’s style settings, and local date and time. Guests
send none of their own data. The local database is unencrypted. Ask “what do you store about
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
