# ROVER AI Brain

Hybrid tabletop companion AI for a shared Raspberry Pi 4. The Python core uses the standard library; audio and cloud intelligence are optional.

**Start here:** [Current project context, working Windows launch and next steps](PROJECT_STATUS.md).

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
