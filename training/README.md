# Local model

1. Open `rover_finetune.ipynb` in Google Colab with a T4 GPU and run all. The results are saved to Google Drive, in `rover`.
2. Start the server: `llama-server -m rover-q4.gguf -c 2048 --reasoning-budget 0 --port 8080`
3. In PowerShell: `.\rover-voice.ps1 -Online -Cloud local -TestJarvis`
   Text only: set `ROVER_CLOUD_PROVIDER=local`, then `python rover.py --online`.

To change what Rover says, edit `make_data.py` or the `.txt` lists, run
`make_data.py`, and train again.
