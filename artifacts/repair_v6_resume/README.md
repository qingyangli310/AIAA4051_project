# Repair v6 resume Trace checkpoint

This is the CUDA-trained Repair v6, initialized from frozen Generator v9.
500 Repair Train examples, 3 epochs, seed 42, learning rate 5e-5,
Adafactor, bfloat16. Training took 294.81 seconds.

Weights: `checkpoint-final/model.safetensors` via Git LFS.
SHA-256: `aaa1a63abf0da7fa18c972113f002f42b11d7538c77d179cef308e6d416ebbea`.

Use `--repair-prompt-protocol resume_trace_v1 --repair-output-format trace_only
--repair-num-beams 4`. This checkpoint generates a suffix Trace from the
verifier-selected resume state. The adapter prepends the unchanged prefix.
It is not compatible with the v4 complete-path prompt.

Training report: `results/repair_v6_resume/run_report.json`.
Data: `data/repair_v6_resume/`. Full reproduction:
`docs/REPAIR_V6_RUNBOOK.md`.
