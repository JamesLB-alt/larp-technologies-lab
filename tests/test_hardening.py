"""Tests added after the independent security review."""
import json
import os
import subprocess
import sys
import types

import pytest

import lab
from lab import models
from lab.evals import Example, run_eval
from lab.models import UnsafeModelError

HOSTILE_ENV = {
    "HF_HUB_CACHE": "/tmp/elsewhere", "HUGGINGFACE_HUB_CACHE": "/tmp/elsewhere2", "HF_XET_CACHE": "/tmp/xet",
    "HF_ENDPOINT": "http://mirror.invalid", "HF_HUB_OFFLINE": "0", "HF_TOKEN": "hf_fake",
}


def test_stray_env_cannot_move_cache_redirect_endpoint_or_go_online():
    code = (
        "import lab, json\nfrom huggingface_hub import constants as c\n"
        "print(json.dumps([c.HF_HUB_CACHE, c.ENDPOINT, c.HF_HUB_OFFLINE, str(getattr(c, 'HF_XET_CACHE', lab.CACHE_DIR))]))"
    )
    out = subprocess.run([sys.executable, "-c", code], env={**os.environ, **HOSTILE_ENV}, capture_output=True, text=True, check=True)
    cache, endpoint, offline, xet = json.loads(out.stdout)
    assert cache.startswith(str(lab.CACHE_DIR)) and xet.startswith(str(lab.CACHE_DIR))
    assert endpoint == "https://huggingface.co"
    assert offline is True


def test_python_and_venv_guard():
    lab._require_lab_python((3, 12), str(lab.LAB_ROOT / ".venv"))
    with pytest.raises(RuntimeError, match="uv run"):
        lab._require_lab_python((3, 14), str(lab.LAB_ROOT / ".venv"))
    with pytest.raises(RuntimeError, match="uv run"):
        lab._require_lab_python((3, 12), "/usr/local")


def test_load_refuses_remote_code_and_disables_trust(monkeypatch, tmp_path):
    monkeypatch.setattr(models, "local_path", lambda repo_id: tmp_path)
    (tmp_path / "tokenizer_config.json").write_text(json.dumps({"auto_map": {"AutoTokenizer": ["evil/repo--tok.Cls", None]}}))
    with pytest.raises(UnsafeModelError, match="auto_map"):
        models.load("mlx-community/x")

    (tmp_path / "tokenizer_config.json").write_text("{}")
    (tmp_path / "config.json").write_text(json.dumps({"nested": [{"model_file": "custom.py"}]}))
    with pytest.raises(UnsafeModelError, match="model_file"):
        models.load("mlx-community/x")

    (tmp_path / "config.json").write_text("{}")
    import mlx_lm

    called = {}
    monkeypatch.setattr(mlx_lm, "load", lambda path, **kw: called.update(path=path, **kw) or ("m", "t"))
    assert models.load("mlx-community/x") == ("m", "t")
    assert called["tokenizer_config"] == {"trust_remote_code": False}


def _fake_hub(monkeypatch, files, sha="abc123"):
    import huggingface_hub

    calls = []
    info = types.SimpleNamespace(sha=sha, siblings=[types.SimpleNamespace(rfilename=f, size=10) for f in files])
    monkeypatch.setattr(huggingface_hub, "HfApi", lambda **kw: types.SimpleNamespace(model_info=lambda *a, **k: info))
    monkeypatch.setattr(huggingface_hub, "snapshot_download", lambda repo_id, **kw: calls.append(kw) or str(lab.CACHE_DIR))
    monkeypatch.setattr(models, "_go_online", lambda: None)
    return calls


def test_pull_uses_allowlist_pinned_revision_and_no_token(monkeypatch):
    calls = _fake_hub(monkeypatch, ["model.safetensors", "config.json", "evil.py", "pytorch_model.bin"])
    models.pull("mlx-community/x")
    (kw,) = calls
    assert kw["allow_patterns"] == models.SAFE_PATTERNS and kw["token"] is False and kw["revision"] == "abc123"


def test_pull_refuses_before_downloading(monkeypatch):
    calls = _fake_hub(monkeypatch, ["pytorch_model.bin", "config.json"])
    with pytest.raises(UnsafeModelError):
        models.pull("mlx-community/x")
    with pytest.raises(UnsafeModelError):
        models.pull("stranger/x")
    assert calls == []


def test_pull_refuses_in_an_offline_process():
    import huggingface_hub  # noqa: F401  (already imported offline in this process)

    with pytest.raises(UnsafeModelError, match="lab models pull"):
        models._go_online()


def test_repo_id_trailing_newline_refused():
    with pytest.raises(UnsafeModelError):
        models.check_repo_id("mlx-community/x\n")


def test_generate_passes_max_tokens(monkeypatch):
    import mlx_lm

    seen = {}
    monkeypatch.setattr(mlx_lm, "generate", lambda m, t, **kw: seen.update(kw) or "out")
    tok = types.SimpleNamespace(chat_template=None)
    assert models.generate(None, tok, "hi", max_tokens=7) == "out" and seen["max_tokens"] == 7


def test_remove_cached_deletes_real_weights_not_just_links(monkeypatch, tmp_path):
    import huggingface_hub

    (tmp_path / "hub").mkdir()  # a temporary cache, so the test also passes where no model was ever downloaded
    monkeypatch.setattr(models, "CACHE_DIR", tmp_path)

    executed = []
    strategy = types.SimpleNamespace(expected_freed_size=123, execute=lambda: executed.append(True))
    repo = types.SimpleNamespace(repo_id="mlx-community/x", revisions=[types.SimpleNamespace(commit_hash="r1")])
    cache = types.SimpleNamespace(repos=[repo], delete_revisions=lambda *revs: executed.append(revs) or strategy)
    monkeypatch.setattr(huggingface_hub, "scan_cache_dir", lambda *a, **k: cache)
    assert models.remove_cached("mlx-community/x") == 123
    assert executed == [("r1",), True]
    with pytest.raises(models.ModelNotDownloadedError):
        models.remove_cached("mlx-community/other")


EX = [Example("a", "1"), Example("b", "2")]


def test_scorer_bug_stops_the_run_instead_of_reporting_zero():
    def buggy(o, a):
        raise ValueError("bug in my scorer")

    with pytest.raises(ValueError):
        run_eval(lambda p: "1", EX, scorer=buggy)


def test_all_generations_failing_is_an_error_not_zero_percent():
    def gen(p):
        raise RuntimeError("model broke")

    with pytest.raises(RuntimeError, match="every generation failed"):
        run_eval(gen, EX, scorer=lambda o, a: True)


def test_errors_are_counted():
    def gen(p):
        if p == "a":
            raise RuntimeError("x")
        return "2"

    r = run_eval(gen, EX, scorer=lambda o, a: o == a)
    assert r["n_errors"] == 1 and r["accuracy"] == 0.5


@pytest.mark.parametrize("q", ['Is it "good"', "back\\slash \\", 'triple """ quote', "[/red] markup"])
def test_generated_run_py_always_compiles(tmp_path, q):
    from lab.cli import new_experiment

    p = new_experiment(q, root=tmp_path)
    compile((p / "run.py").read_text(), "run.py", "exec")


def test_template_junk_files_are_ignored(tmp_path, monkeypatch):
    from lab import cli

    junk = cli.EXPERIMENTS / "_template" / ".DS_Store"
    junk.write_bytes(b"\x00\xff")
    try:
        p = cli.new_experiment("junk?", root=tmp_path)
        assert not (p / ".DS_Store").exists()
    finally:
        junk.unlink()


def test_local_path_finds_pinned_download_without_network(monkeypatch, tmp_path):
    import huggingface_hub

    (tmp_path / "hub").mkdir()
    monkeypatch.setattr(models, "CACHE_DIR", tmp_path)

    rev = lambda name, when, files: types.SimpleNamespace(
        snapshot_path=tmp_path / name, last_modified=when, files=[types.SimpleNamespace(file_name=f) for f in files])
    repo = types.SimpleNamespace(repo_id="mlx-community/x", revisions=[
        rev("old", 1, ["model.safetensors"]), rev("new", 2, ["model.safetensors"]), rev("partial", 3, ["config.json"])])
    monkeypatch.setattr(huggingface_hub, "scan_cache_dir", lambda *a, **k: types.SimpleNamespace(repos=[repo]))
    assert models.local_path("mlx-community/x") == tmp_path / "new"
    with pytest.raises(models.ModelNotDownloadedError, match="lab models pull"):
        models.local_path("mlx-community/missing")
