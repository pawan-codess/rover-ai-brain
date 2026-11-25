# ROVER AI Brain

Rover is the AI brain for a shared Raspberry Pi 4. See [project status](PROJECT_STATUS.md).

## Start Rover on Windows

From the configured repository in PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Online -Cloud groq -BackupCloud gemini -GroqModel openai/gpt-oss-120b -TestJarvis -VerboseAudio -WakeBeep -FollowupSeconds 12
```

Enter keys privately. Say **Hey Jarvis** until your Hey Rover model is validated. Press `Ctrl+C` to stop. Routine starts need no reinstall. See [setup and troubleshooting](docs/TESTING.md).

## Privacy

Rover processes microphone audio locally and sends no audio to Groq or Gemini.
Cloud requests carry the current text (the transcript in voice mode), recent
conversation text, relevant saved facts, the robot’s style settings, and local
date and time. The local database is unencrypted. Ask “what do you store about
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

Use Python 3.11. On Windows use `py -3.11 install.py` and run scripts with
`.venv\Scripts\python.exe`; on Linux use `.venv/bin/python`. The browser demo is at
`http://127.0.0.1:8765`.

Enter `help` for conversation, facts and reminder commands.

- [Audio installation, tests and benchmarks](docs/TESTING.md)
- [Configuration, privacy and teammate integration](docs/ARCHITECTURE.md)
- [Pi deployment](deployment/README.md) · [Viva](docs/VIVA.md)
