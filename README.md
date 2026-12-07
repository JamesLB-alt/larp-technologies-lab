# AI Lab

A personal research workspace for working like an applied scientist:
**question -> hypothesis -> experiment -> measure -> write up what surprised you.**
Everything runs locally on this Mac (MLX). No paid APIs, no cloud, no accounts.

## Daily use
```bash
cd ~/ai-lab
uv run lab new "your question here"     # scaffolds experiments/<date>-<slug>/
uv run lab ls                           # experiments and how many runs each has
uv run lab show <part-of-name>          # logged runs for one experiment
uv run lab models                       # downloaded models and disk used
uv run lab models pull mlx-community/<name>
uv run lab models rm mlx-community/<name>
uv run pytest                           # the lab's own tests
```

## Layout
- `lab/` - shared toolkit: `models.py` (safe loading), `evals.py` (eval runner + your `score()`), `track.py` (run log), `cli.py`.
- `experiments/` - one folder per question. `_template/` is what `lab new` copies.
- `runs.db` - local SQLite log of every run (not in git). `.cache/hf/` - downloaded models (not in git).
- `docs/` - design and build plan.

## Safety rules (enforced in code, covered by tests)
- **Isolated Python.** Everything lives in `.venv` (Python 3.12, managed by `uv`). System Python is untouched. Nothing needs `sudo`.
- **Only `lab models pull` uses the network.** `load()` is offline, so running an experiment cannot download anything.
- **Allowlisted file types only.** Safetensors weights and plain-text config/tokenizer files. Pickle weights (`.bin`/`.pt`) and repo-supplied Python are never downloaded.
- **Trusted orgs.** Only `mlx-community` by default; anything else needs `--allow-untrusted-org`.
- **Size and disk guards.** Weights over 14 GB refused without `--force`; downloads refused under 50 GB free disk; warning past 60 GB of models.
- **No tokens, no telemetry.** Hugging Face telemetry is off and no auth token is ever sent.
- **No servers.** Models load inside the Python process; nothing listens on any port.
- **Pinned dependencies.** `uv.lock` records exact versions and hashes. Upgrade deliberately with `uv lock --upgrade`.

## Uninstall
```bash
rm -rf ~/ai-lab
brew uninstall uv
rm -rf ~/.cache/uv
```
