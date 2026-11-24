# ROVER AI Brain

Hybrid tabletop companion AI for a shared Raspberry Pi 4. The Python core uses the standard library; audio and cloud intelligence are optional.

**Start here:** [Current project context, working Windows launch and next steps](PROJECT_STATUS.md).

## Start Rover on Windows

For an already configured laptop, open PowerShell and run:

```powershell
cd C:\Users\Hello\rover-ai-brain
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -Online -Cloud groq -BackupCloud gemini -GroqModel openai/gpt-oss-120b -TestJarvis -VerboseAudio -WakeBeep -FollowupSeconds 12
```

Enter the API keys privately when prompted. Say **Hey Jarvis** for now; remove `-TestJarvis` only after installing a validated Hey Rover wake model. Press `Ctrl+C` to stop. No reinstall is needed for routine startup. For first-time setup or troubleshooting, see [Testing](docs/TESTING.md).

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

Enter `help`. Try `My favorite food is momo`, `Show history`, `Remind me to study`,
`Make it ten minutes`, `Wake me up at 7 am`, `List reminders`, `Cancel reminder 1`,
`Call yourself Milo`, or `Personality playful`.

- [Audio installation, tests and benchmarks](docs/TESTING.md)
- [Configuration, privacy and teammate integration](docs/ARCHITECTURE.md)
- [Pi deployment](deployment/README.md) · [Viva](docs/VIVA.md)
