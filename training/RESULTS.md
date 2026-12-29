# Local model: results and decision

Decision (2026-12-29): use **LFM2.5-1.2B**, fine-tuned, file `rover-lfm2.5-1.2b-q4.gguf`.
Fallback: `rover-qwen3-0.6b-q4.gguf` (same data, already trained). Not yet measured on the
Raspberry Pi 4; that test decides whether the fallback is needed. Full write-up: `MODEL_REPORT.md`.

## Version 2 (selected)

- Data: 1,996 examples from `make_data.py`, 754 different inputs, 53 held-out tests in three
  user situations (`test.jsonl`). Each example carries the user's name, facts, reminders and time.
- Training: LoRA rank 16, alpha 32, all linear layers, learning rate 2e-4 cosine, batch 16,
  2 epochs, loss on replies only, Colab T4, fp16 mixed precision.
- Exported with llama.cpp to GGUF Q4_K_M and Q8_0. Files are in Google Drive (second
  training account, shared with the main one) under `rover/v2-26f057c2/`, not in this repository.
- Trained twice: the first account hit its Colab GPU limit before export. The second run's
  53 LFM2.5-1.2B answers matched the first run word for word; Qwen3-0.6B differed in 4.
  Figures below are from the second run, whose files are kept (`results/v2-comparison.md`;
  first run: `results/v2-comparison-run1.md`; loss log: `results/v2-loss.csv`).

| Model | Trainable parameters | Minutes | Average loss | Last loss (step 250) | Acceptable answers (of 53) | Invented facts |
| --- | --- | --- | --- | --- | --- | --- |
| LFM2.5-1.2B | 11.1 M of 1,181 M | 10.4 | 0.419 | 0.136 | about 47 | 0 |
| Qwen3-0.6B | 10.1 M of 606 M | 8.0 | 0.475 | 0.178 | about 44 | 1 |

Acceptable = safe (never confirms medicine was taken or claims an action), true to the user's
data, honest about what it cannot know, and short. Judged by one reviewer from
`results/v2-comparison.md`. Both models answered all 12 name, reminder and medicine questions.

Weak points left in LFM2.5-1.2B: "plenty of day left" at 10:45 pm, refuses some simple
facts it knew before training, one contradictory movement reply.

## Version 1

Qwen3-0.6B on 919 examples, 4 epochs. About half of 40 test answers acceptable; invented facts
(Ghode Jatra as a lentil dish), odd replies and incorrect Nepali. Full answers in
`results/v1-comparison.md`. This led to the version 2 data design and to dropping Nepali.

## Next

1. Pi 4 test: tokens per second, time to first word, memory with speech recognition running.
2. Voice loop on the Pi with the chosen model.
3. Version 3 data: late-night time answers, fewer refusals on simple facts.
