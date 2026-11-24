# Pipeline benchmark

Record up to 30 seconds of consented 16 kHz mono PCM16 speech. Leave roughly half a second of ambient audio at the start. Keep recordings and weights outside the repository.

```sh
python benchmark_pipeline.py input.wav --vosk-model /path/to/vosk --runs 3
python benchmark_pipeline.py input.wav --whisper-model /path/to/tiny.en --whisper-threads 2 --runs 3
```

Add `--piper-model VOICE.onnx` for Piper or `--local --local-port 8080` for a running llama.cpp server. The program reports the backend that actually replied. `--fixture-transcript time` replaces STT with a fixed transcript and identifies the result as simulated. Cloud benchmarking is opt-in via `--online`.

The benchmark times cold initialization and repeated VAD, STT, response and WAV synthesis stages. First-response latency is measured when complete reply text is available. The tool excludes playback and network server memory. Python `tracemalloc` counts Python-tracked allocations and adds overhead. Process peak RSS includes native libraries in the Python process and may contain earlier allocations. It excludes external subprocesses such as eSpeak and llama.cpp. On Windows the RSS metric is marked unavailable.

## Linux x86-64 evidence

On Python 3.11.17, using a 0.952-second upstream wake fixture, adaptive VAD, a simulated STT transcript, offline time reply and real eSpeak NG synthesis, the two measured runs took 25.41 ms and 20.52 ms end to end. TTS took 11.74 ms and 9.73 ms. Cold initialization was 2.54 ms. Process peak RSS was 26,431,488 bytes, with 230,299 peak tracked Python allocation bytes. The simulated STT timings carry no recognition performance information.

A resource-limited laptop benchmark is not actual Raspberry Pi performance. Start llama.cpp with `llama-server -t 2` and a local GGUF. On Linux, `taskset` can restrict CPU affinity and a user-accessible cgroup can cap memory. Record those limits and collect separate server RSS. Repeat on the Pi with the other team members’ workloads active.
