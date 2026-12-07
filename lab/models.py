"""Safe model loading on MLX.

Safety rules enforced here (see docs/specs):
  * Downloads happen ONLY in `pull()`. `load()` is offline, so running an
    experiment can never reach the network.
  * Only an allowlist of file types is ever fetched: safetensors weights plus
    plain-text config/tokenizer files. Pickle weights and repo-supplied Python
    are never downloaded, so there is nothing on disk that could execute.
  * Repos outside ALLOWED_ORGS need an explicit opt-in.
  * Weights over MAX_WEIGHT_GB are refused (24 GB Mac); cache over 60 GB warns.
"""
import re
import shutil
from pathlib import Path

from rich.console import Console

from lab import CACHE_DIR

ALLOWED_ORGS = {"mlx-community"}
SAFE_PATTERNS = ["*.safetensors", "*.json", "*.txt", "*.model", "*.jinja"]
MAX_WEIGHT_GB = 14
_REPO_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
_console = Console(stderr=True)


class UnsafeModelError(Exception):
    pass


class ModelNotDownloadedError(Exception):
    pass


def check_repo_id(repo_id: str, allow_untrusted_org: bool = False) -> None:
    if not _REPO_ID.match(repo_id) or ".." in repo_id:
        raise UnsafeModelError(f"Not a valid Hugging Face repo id: {repo_id!r} (expected 'org/name')")
    org = repo_id.split("/")[0]
    if org not in ALLOWED_ORGS and not allow_untrusted_org:
        raise UnsafeModelError(
            f"'{org}' is not in the trusted orgs {sorted(ALLOWED_ORGS)}. "
            "If you have checked this repo yourself, pass --allow-untrusted-org."
        )


def check_repo_files(files: list[str]) -> list[str]:
    """Return the download allowlist, or refuse a repo with no safetensors weights."""
    if not any(f.endswith(".safetensors") for f in files):
        raise UnsafeModelError(
            "This repo has no .safetensors weights. Pickle formats (.bin/.pt) can run "
            "code when loaded, so the lab will not download it."
        )
    return list(SAFE_PATTERNS)


def check_size(weight_bytes: int, force: bool = False) -> None:
    if weight_bytes > MAX_WEIGHT_GB * 2**30 and not force:
        raise UnsafeModelError(
            f"Weights are {weight_bytes / 2**30:.1f} GB, over the {MAX_WEIGHT_GB} GB limit "
            "for a 24 GB Mac. Pass --force only if you know it fits."
        )


def cache_usage_bytes() -> int:
    return sum(p.stat().st_size for p in CACHE_DIR.rglob("*") if p.is_file() and not p.is_symlink())


def warn_if_cache_large(limit_gb: float = 60) -> bool:
    used = cache_usage_bytes() / 2**30
    if used > limit_gb:
        _console.print(
            f"[yellow]Model cache is {used:.1f} GB (soft cap {limit_gb:g} GB). "
            "Free space with `lab models rm <repo>`.[/yellow]"
        )
        return True
    return False


def pull(repo_id: str, force: bool = False, allow_untrusted_org: bool = False) -> Path:
    """The only function in the lab that touches the network."""
    from huggingface_hub import HfApi, snapshot_download

    check_repo_id(repo_id, allow_untrusted_org)
    info = HfApi().model_info(repo_id, files_metadata=True, token=False)
    siblings = info.siblings or []
    patterns = check_repo_files([s.rfilename for s in siblings])
    check_size(sum(s.size or 0 for s in siblings if s.rfilename.endswith(".safetensors")), force)
    free = shutil.disk_usage(CACHE_DIR).free
    if free < 50 * 2**30:
        raise UnsafeModelError(f"Only {free / 2**30:.0f} GB free on disk; keeping 50 GB headroom.")
    path = snapshot_download(repo_id, allow_patterns=patterns, token=False)
    warn_if_cache_large()
    return Path(path)


def local_path(repo_id: str) -> Path:
    from huggingface_hub import snapshot_download

    check_repo_id(repo_id, allow_untrusted_org=True)  # format check; trust was decided at pull time
    try:
        return Path(snapshot_download(repo_id, allow_patterns=SAFE_PATTERNS, local_files_only=True, token=False))
    except Exception as e:
        raise ModelNotDownloadedError(
            f"{repo_id} is not downloaded. Run: uv run lab models pull {repo_id}"
        ) from e


def load(repo_id: str):
    """Load an already-downloaded model. Never downloads."""
    path = local_path(repo_id)
    import mlx_lm

    return mlx_lm.load(str(path))


def generate(model, tokenizer, prompt: str, max_tokens: int = 256) -> str:
    import mlx_lm

    if getattr(tokenizer, "chat_template", None):
        prompt = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}], add_generation_prompt=True, tokenize=False
        )
    return mlx_lm.generate(model, tokenizer, prompt=prompt, max_tokens=max_tokens, verbose=False)


def list_cached() -> list[tuple[str, int]]:
    from huggingface_hub import scan_cache_dir

    hub = CACHE_DIR / "hub"
    if not hub.exists():
        return []
    return sorted((r.repo_id, r.size_on_disk) for r in scan_cache_dir(hub).repos)


def remove_cached(repo_id: str) -> None:
    check_repo_id(repo_id, allow_untrusted_org=True)
    target = (CACHE_DIR / "hub" / ("models--" + repo_id.replace("/", "--"))).resolve()
    if CACHE_DIR.resolve() not in target.parents or not target.is_dir():
        raise ModelNotDownloadedError(f"{repo_id} is not in the lab cache.")
    shutil.rmtree(target)
