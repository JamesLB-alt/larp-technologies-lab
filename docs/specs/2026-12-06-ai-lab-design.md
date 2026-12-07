# AI Lab — Design

## Intent
A personal research workspace for working the way applied scientists at AI labs do:
pick an interesting question → hypothesis → experiment → measure → write up what surprised you.
New experiments should be startable in minutes, whenever something catches the user's interest.
Learning is folded in: when an experiment needs a concept (attention, LoRA, probing), the user writes
that core piece themselves (Quantum Lab pattern — scaffold done, user writes the TODOs).

## Goals
- `lab new "<question>"` scaffolds a dated experiment folder with a write-up template, config, and run script.
- Every run is logged (config, model, metrics, timestamp, git-less hash of config) and comparable via `lab ls` / `lab show`.
- One shared toolkit (`lab/`) that grows with each experiment: model loading, eval helpers, tracking.
- Three experiment kinds supported: (1) behavior/prompting evals on local open models, (2) LoRA fine-tuning small models, (3) interpretability (activations, probes) on small models.

## Non-goals
- No paid APIs, no cloud GPUs, no accounts. Everything runs on the M4 / 24 GB Mac.
- No pretraining at scale, no models above ~8B (4-bit).
- No fancy web dashboard in v1 — terminal tables + matplotlib PNGs saved per experiment.

## Anti-goals (failure even if it "works")
- Anything that touches the system outside `~/ai-lab` beyond the minimum listed below, needs `sudo`, or changes global Python.
- Loading model files that can execute code on load.
- Framework overhead that makes starting an experiment slower than ~5 minutes.

## Safety constraints ("secure and doesn't corrupt my laptop")
- **Isolation:** `uv` (installed via Homebrew) manages a project-local `.venv` pinned to Python 3.12. System Python 3.14 and global site-packages are never touched. No `sudo`.
- **Model files:** download only from Hugging Face, prefer the `mlx-community` org; **safetensors only** (pickle `.bin`/`.pt` files can run arbitrary code when loaded); `trust_remote_code` always off.
- **Disk:** HF cache redirected into `~/ai-lab/.cache/hf`; `lab models` lists sizes; `lab models rm` deletes. Soft cap warning at 60 GB.
- **Network:** any local model server binds to `127.0.0.1` only, never `0.0.0.0`.
- **Memory:** default to models ≤ 4B 4-bit; warn before loading anything whose size exceeds ~14 GB.
- **Clean uninstall:** `rm -rf ~/ai-lab` + `brew uninstall uv` removes everything. Documented in README.

## Approaches considered
- **A. Own small harness repo (CHOSEN)** — plain Python + MLX + tiny CLI + SQLite tracking. Fast start, user understands every piece, toolkit grows organically.
- B. Jupyter + MLflow — familiar charts, but notebook hidden state hurts reproducibility.
- C. Hydra + MLflow + Inspect — industry-grade, but weeks of framework learning before first result.
User picked A. Pieces of C (e.g. Inspect) can be adopted later per-experiment.

## Design (builder's call unless marked)
```
~/ai-lab/
  pyproject.toml        # uv project, python 3.12, deps: mlx, mlx-lm, numpy, pyyaml, rich, matplotlib
  lab/
    cli.py              # `lab new | ls | show | models`
    models.py           # load(name) → (model, tokenizer) via mlx-lm, safetensors-only guard
    evals.py            # run a dataset of {prompt, answer} through a model, score, return metrics
    track.py            # SQLite at runs.db: experiment, run_id, config json, metrics json, time
  experiments/
    _template/          # README.md (question/hypothesis/setup/results/surprises), config.yaml, run.py
    2026-12-06-does-cot-help-small-models/   # first experiment (smoke test, see below)
  docs/specs/
  .cache/hf/            # gitignored
```
- Git: `~/ai-lab` is a local git repo (no remote) so every experiment is versioned. Builder's call.
- **User writes (TODOs):** the scoring function in `evals.py` (what counts as "correct" is the core eval-design judgment) and the hypothesis + analysis in experiment 1. Everything else scaffolded.

## First experiment (builder's call — smoke test that exercises the whole loop)
"Does chain-of-thought prompting help a small model on multi-step arithmetic?"
Compare Qwen2.5-0.5B vs 1.5B (4-bit, mlx-community), direct answer vs "think step by step", on ~100
generated arithmetic problems. Output: accuracy table + one bar chart + filled-in README.

## Left to the builder
Exact CLI library, dataset generator details, table formatting, chart styling, model picks within the size limits.
