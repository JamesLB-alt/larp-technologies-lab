# LARP Technologies Lab

_An independent AI research lab, running entirely on this Mac._

A personal research workspace for working like an applied scientist:
**question -> hypothesis -> experiment -> measure -> write up what surprised you.**
Everything runs locally on this Mac (MLX). No paid APIs, no cloud, no accounts.

Live site: https://larp-technologies-lab.vercel.app

## Run it yourself
You need an Apple Silicon Mac (the lab uses MLX) and [uv](https://docs.astral.sh/uv/).
```bash
git clone https://github.com/JamesLB-alt/larp-technologies-lab.git ai-lab
cd ai-lab
uv sync            # creates .venv with the pinned dependencies
uv run pytest      # the lab's own tests
```
The nozzle experiment needs no model download:
```bash
uv run python experiments/2026-12-07-can-a-tiny-neural-net-learn-rocket-nozzle-physics/run.py
uv run lab site    # builds the website into site/, including the interactive lab
```
Experiments that use a language model need it downloaded first with `uv run lab models pull`.
The browser tests for the interactive lab also need Node 22 or newer; without it they are skipped.
`deploy.sh` publishes to the author's own Vercel project and will not work for anyone else.

## Daily use
```bash
cd ~/ai-lab          # or wherever you cloned it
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
- **Isolated Python.** Everything lives in `.venv` (Python 3.12, managed by `uv`). The lab refuses to run from any other Python. System Python is untouched. Nothing needs `sudo`.
- **Offline by default.** Every lab process starts locked offline. Only the `lab models pull` command can lift that, and only in its own process - an experiment cannot download anything, even by accident.
- **Allowlisted file types only.** Safetensors weights and plain-text config/tokenizer files. Pickle weights (`.bin`/`.pt`) and repo-supplied Python are never downloaded.
- **No custom model code.** A model whose config asks the loader to run its own Python (`auto_map`, `model_file`) is refused at download and again at load; `trust_remote_code` is always off.
- **Trusted orgs.** Only `mlx-community` by default; anything else needs `--allow-untrusted-org`. Downloads are pinned to the exact revision that was checked.
- **Size and disk guards.** Weights over 14 GB refused without `--force`; downloads refused under 50 GB free disk; warning past 60 GB of models.
- **Pinned locations.** Cache path and download server are forced on every start, so stray environment variables cannot move downloads outside `~/ai-lab` or point them at another server.
- **No tokens, no telemetry.** Hugging Face telemetry is off and no auth token is ever sent.
- **No servers.** Models load inside the Python process; nothing listens on any port.
- **Honest numbers.** A bug in `score()` or a model that fails on every example stops the run instead of logging a fake 0%.
- **Pinned dependencies.** `uv.lock` records exact versions and hashes. Upgrade deliberately with `uv lock --upgrade`.

## Uninstall
```bash
rm -rf ~/ai-lab
brew uninstall uv
rm -rf ~/.cache/uv
```

## Contributing
Suggestions are welcome as pull requests. See `CONTRIBUTING.md`.

## Licence
MIT. See `LICENSE`.
