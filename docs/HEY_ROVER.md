# Hey Rover recording checklist

1. **Get consent.** Recruit four or more speakers, including the owner and
   Nepali-accented volunteers. Keep training, calibration and evaluation speakers
   and sessions separate. Vary distance, speaking speed, room and background
   noise. Record “Hey Rover” for positives and ordinary speech, TV or near-misses
   like “Hey Robert” for negatives. Trim unnecessary trailing silence on training positives.
2. **Record privately.** Activate the voice environment after installing wake
   assets through the explicit Jarvis setup. Use a private `wake-data` directory
   outside Git. The recorder saves 16 kHz mono PCM16 WAV files under each split
   and class. Spread the counts across the speakers assigned to each split.

   ```sh
   python -m pip install scikit-learn onnx
   python -m tools.record_wake wake-data train positive --count 60
   python -m tools.record_wake wake-data train negative --count 60
   python -m tools.record_wake wake-data calibration positive --count 30
   python -m tools.record_wake wake-data calibration negative --count 30
   python -m tools.record_wake wake-data eval positive --count 30
   python -m tools.record_wake wake-data eval negative --count 60 --seconds 30
   python -m tools.record_wake wake-data eval negative --count 60 --seconds 30
   ```

3. **Train and evaluate.** Choose settings on calibration only, then evaluate
   once on held-out recordings. Replace `0.5` below with your chosen threshold.
   The report prints missed wakes, false activations per hour and `accepted`.
   Acceptance requires at least 20 holdout positives and one hour of negatives,
   at most 10% misses and at most one false activation per hour. Keep rejected
   candidates private and collect a fresh holdout after changing the model.

   ```sh
   python -m tools.train_wake wake-data hey_rover.onnx --train-only
   python -m tools.train_wake wake-data hey_rover.onnx --calibrate --consecutive 3
   python -m tools.train_wake wake-data hey_rover.onnx --evaluate-only --threshold 0.5 --consecutive 3
   ```

4. **Install accepted models only.** This command prints the target and copies
   the candidate. It honors `ROVER_WAKE_MODEL`; otherwise the target is
   `%LOCALAPPDATA%\ROVER\models\wake\hey_rover.onnx` on Windows or
   `~/.local/share/ROVER/models/wake/hey_rover.onnx` on Linux.

   ```sh
   python -c "from pathlib import Path; from shutil import copyfile; from rover.audio.wake import default_wake_model; p=Path(default_wake_model()); p.parent.mkdir(parents=True, exist_ok=True); print(p); copyfile('hey_rover.onnx', p)"
   python -m tools doctor
   python -m tools.voice_launcher --wake-threshold 0.5 --wake-consecutive 3
   ```

   Use the chosen threshold and frame count. Jarvis remains an explicit test
   mode. Generated audio verifies the workflow only. Keep generated models,
   recordings and credentials out of the repository.

For a separate experiment, add `--phrase-aligned` to `--train-only` and use
a new ONNX path. It selects five windows near an estimated speech ending
without editing WAVs. Re-run both models on calibration. Evaluation now uses
complete 80 ms frames without artificial padding, so old counts may differ.

For history checks, run `python -m tools.wake_context DATA MODEL --room-wav ROOM.wav`.
Use a wake-free room recording outside the final eval split. The report separates
cold replay, continuous room-prefixed replay, and the live pipeline's first wake.
