# Training "Hey Rover"

Run every command in PowerShell from `C:\Users\Hello\rover-ai-brain`.
Recordings stay on your laptop in `wake-data`; never add them to Git.

## Before you start

- **Consent.** At least four people agree to be recorded. The recorder asks
  before every run.
- **Keep people apart.** Training, calibration and evaluation must use
  different speakers. With four people: A and B train, C calibrates, D tests.
- **Vary it.** Mix distances (0.5 to 2 m), speeds, rooms and background noise.

Set up once:

```powershell
$py = ".\.venv\Scripts\python.exe"; $data = "$env:USERPROFILE\wake-data"
& $py -m pip install scikit-learn onnx
```

Open a new window later? Run the `$py = ...` line again first.

## 1. Record

Each clip records 2 seconds after you press Enter. Say "Hey Rover" once
for a positive clip. Negative clips are anything else: talking, TV, music,
silence, and near misses like "Hey Robert", "Rover" or "Hey over".

| Who | Command |
|---|---|
| A, then B (30 each) | `& $py -m tools.record_wake $data train positive --count 30` |
| A and B | `& $py -m tools.record_wake $data train negative --count 60` |
| C | `& $py -m tools.record_wake $data calibration positive --count 30` |
| C, 30 s each | `& $py -m tools.record_wake $data calibration negative --count 30 --seconds 30` |
| D | `& $py -m tools.record_wake $data eval positive --count 30` |
| D, twice (1 hour total) | `& $py -m tools.record_wake $data eval negative --count 60 --seconds 30` |

For the hour of evaluation negatives, leave normal room life or TV running.

## 2. Train and choose a threshold

```powershell
& $py -m tools.train_wake $data "$data\hey_rover_v1.onnx" --train-only
& $py -m tools.train_wake $data "$data\hey_rover_v1.onnx" --calibrate --consecutive 3
```

The second command prints one block per threshold. Pick the **highest**
threshold whose `missed_rate` is at most `0.1` and `false_activations` is `0`.
If none qualifies, record more training clips, train to a new name such as
`hey_rover_v2.onnx` (optionally adding `--phrase-aligned`), and calibrate again.

## 3. Test once on unseen data

Replace `0.6` with your threshold:

```powershell
& $py -m tools.train_wake $data "$data\hey_rover_v1.onnx" --evaluate-only --threshold 0.6 --consecutive 3
```

It passes only if it prints `"accepted": true`: at most 10% missed wakes and at
most one false wake per hour. If it fails, do not tune on these clips. Change
the training data, then record a fresh evaluation set with a new speaker.

## 4. Install and use

```powershell
New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\ROVER\models\wake" | Out-Null
Copy-Item "$data\hey_rover_v1.onnx" "$env:LOCALAPPDATA\ROVER\models\wake\hey_rover.onnx"
powershell -NoProfile -ExecutionPolicy Bypass -File .\rover-voice.ps1 -WakeThreshold 0.6 -WakeConsecutive 3 -VerboseAudio -WakeBeep
```

Leave out `-TestJarvis` from now on; the window should say `Wake: Hey Rover`.
Use the same threshold on the Raspberry Pi. Generated or Jarvis audio never
counts as validation.
