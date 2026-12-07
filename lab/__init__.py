"""LARP Technologies Lab: a local-only, safety-first research workspace.

Importing this package locks the Hugging Face libraries down BEFORE they are
imported (they read their settings once, at import time):
  * every cache path is forced inside the repo,
  * the download endpoint is forced to the real huggingface.co,
  * the whole process is OFFLINE unless `lab models pull` flips it,
  * telemetry off, no auth token ever sent.
"""
import os
import sys
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = LAB_ROOT / ".cache" / "hf"


def _require_lab_python(version: tuple, prefix: str) -> None:
    if tuple(version[:2]) != (3, 12) or Path(prefix).resolve() != (LAB_ROOT / ".venv").resolve():
        raise RuntimeError(
            "LARP Technologies Lab must run in its own Python 3.12 environment. "
            "Use `uv run lab ...` / `uv run python ...` inside ~/ai-lab."
        )


_require_lab_python(sys.version_info, sys.prefix)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Forced, never setdefault: a stray global setting must not move downloads outside
# the lab, point them at a different server, or put an experiment online.
os.environ["HF_HOME"] = str(CACHE_DIR)
os.environ["HF_HUB_CACHE"] = str(CACHE_DIR / "hub")
os.environ["HF_XET_CACHE"] = str(CACHE_DIR / "xet")
os.environ["HF_ENDPOINT"] = "https://huggingface.co"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
for _stray in ("HUGGINGFACE_HUB_CACHE", "TRANSFORMERS_CACHE", "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HF_TOKEN_PATH"):
    os.environ.pop(_stray, None)
