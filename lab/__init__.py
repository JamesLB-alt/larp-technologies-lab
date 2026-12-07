"""AI Lab: a local-only, safety-first research workspace.

Importing this package pins every Hugging Face download inside the repo and
turns telemetry off, before any HF library gets a chance to read its config.
"""
import os
import sys
from pathlib import Path

if sys.version_info[:2] != (3, 12):
    raise RuntimeError(
        "AI Lab needs its own Python 3.12. Run via `uv run lab ...` inside ~/ai-lab."
    )

LAB_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = LAB_ROOT / ".cache" / "hf"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Forced (not setdefault): a stray global HF_HOME must not move downloads outside the lab.
os.environ["HF_HOME"] = str(CACHE_DIR)
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
# No implicit auth: never send a token that might live elsewhere on this machine.
os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
