# ROVER AI Brain

ROVER is the Member 3 software for a Raspberry Pi 4 tabletop companion. Its Python 3.11 core uses only the standard library. Text mode, reminders, memory, and the simulator work offline.

## Start

```sh
python rover.py
python demo.py
python sim_demo.py
python -m pytest -q
```

Install pytest to run tests, or use `python install.py` to create a repository-local test environment. The browser demo runs at `http://127.0.0.1:8765` and calls the actual Python brain using temporary storage. Browser speech comes from the browser. The controller simulator uses synthetic audio and logs requests without touching hardware.

Enter `help` for commands. Try `My favorite food is momo`, `Remind me to study`, `Make it 10 minutes`, `Every day at 8 am remind me to stretch`, `Call yourself Milo`, and `Who are you?`. `What about tomorrow?` asks for clarification before changing anything. List and cancel reminders by ID. On restart, an overdue daily reminder is delivered once before it resumes its normal schedule. Medication reminders are convenience features. Use a medically reliable alarm for critical schedules and consult a clinician for medical advice.

The CLI prints an asynchronous reminder on a fresh line while you type. The line editor may leave the prompt above the reminder. Your pending input remains active.

## Settings and privacy

| Environment variable | Default | Behavior |
|---|---:|---|
| `ROVER_DB` | `rover.db` | SQLite database path |
| `ROVER_UTC_OFFSET_MINUTES` | 345 | Fixed local offset, UTC+05:45 for Nepal |
| `ROVER_HISTORY_TURNS` | 6 | Maximum conversation context, from 1 to 20 turns |
| `ROVER_HISTORY_RETENTION` | 100 | Stored turns per profile, from 0 to 500. Set 0 for RAM-only history going forward |
| `ROVER_FOLLOWUP_SECONDS` | 8 | Voice follow-up window, from 0 to 30 seconds |
| `ROVER_LOCAL_PORT` | 8080 | Loopback llama.cpp port |
| `ROVER_CLOUD_TIMEOUT` / `ROVER_LOCAL_TIMEOUT` | 6 / 8 | Provider socket timeouts in seconds |

The SQLite database is **unencrypted**. CLI sessions start on the local default profile. Face-recognition integrations select the active profile. The default profile owns migrated facts and reminders. `Show history` displays recent stored turns with configured local timestamps. `Clear history` clears the active profile’s conversation turns. Use `Forget my favorite food` to delete a saved fact. A forgotten fact can still appear in earlier conversation turns until those turns age out or you clear history. Turning off persistence leaves existing rows on disk. Legacy records remain in the original table for compatibility.

Cloud inference sends recent conversation text and relevant facts to Gemini. Keep secrets out of conversation. Cloud is opt-in and may incur charges. Set `GEMINI_API_KEY` and `ROVER_MODEL` before using `--online`. Use `--local` for a loopback llama.cpp server. Both flags enable fallback from Gemini to local inference, then to offline rules. Supplying neither flag makes no model requests.

## Voice mode

Use Python 3.11. Install system eSpeak and PortAudio where required and choose the relevant profiles in [model validation](docs/model-validation.md).

```sh
python voice_cli.py --vosk-model /path/to/vosk
python voice_cli.py --whisper-model /path/to/whisper-tiny.en --whisper-threads 2
```

Say **Hey Jarvis** with the default wake model, then speak. After the reply, speak again during the follow-up window. `Goodbye` ends the conversation and `stop` continues to request the controller’s stop action while also ending the conversation window. Voice input and playback run half-duplex.

Use `--piper-model /path/to/voice.onnx` and provide its adjacent `.onnx.json` file. `--espeak-voice en` and `--espeak-rate 175` change eSpeak output. `Personality playful` affects wording and greetings. `Style Use short rhymes` supplies a bounded tone preference to model prompts.

## Project documents

- [Teammate integration](docs/teammate-integration.md)
- [Architecture decisions](docs/architecture-decisions.md)
- [Privacy and safety](docs/security-review.md)
- [Verification and manual checks](docs/model-validation.md)
- [Benchmarks](docs/benchmark-results.md)
- [Raspberry Pi deployment](deployment/README.md)
- [Viva guide](docs/viva-guide.md)
