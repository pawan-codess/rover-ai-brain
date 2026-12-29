# Local model

`make_data.py` builds `rover.jsonl` (training) and `test.jsonl` (held-out check) from
`data/chat.txt` and `data/convos.txt`. Every example uses the robot's own prompt code, with
a random user name, saved facts, reminders and time, so the model learns to answer from
that data. Edit the text files, run `python training/make_data.py`, and train again.

1. Open `rover_finetune.ipynb` in Google Colab with a T4 GPU and run all. It trains
   LFM2.5-1.2B and Qwen3-0.6B and writes `comparison.md` with both models' answers.
2. Results are in Google Drive under `rover/v2-...`: `rover-<model>-q4.gguf` and `-q8.gguf`.
3. Start the server: `llama-server -m rover-lfm2.5-1.2b-q4.gguf -c 2048 --port 8080`
4. In PowerShell: `.\rover-voice.ps1 -Online -Cloud local -TestJarvis`
