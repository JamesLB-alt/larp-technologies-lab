import pytest

from lab import models
from lab.models import (
    ModelNotDownloadedError,
    UnsafeModelError,
    check_repo_files,
    check_repo_id,
    check_size,
    warn_if_cache_large,
)


def test_refuses_pickle_only():
    with pytest.raises(UnsafeModelError):
        check_repo_files(["config.json", "pytorch_model.bin"])


def test_allows_safetensors_and_skips_pickle_and_code():
    pats = check_repo_files(
        ["model.safetensors", "pytorch_model.bin", "config.json", "tokenizer.json", "modeling_custom.py"]
    )
    assert "*.safetensors" in pats
    assert not any(p.endswith((".bin", ".pt", ".pth", ".pkl", ".py")) for p in pats)


def test_cache_warning(monkeypatch):
    monkeypatch.setattr(models, "cache_usage_bytes", lambda: 61 * 2**30)
    assert warn_if_cache_large() is True
    monkeypatch.setattr(models, "cache_usage_bytes", lambda: 2**30)
    assert warn_if_cache_large() is False


def test_untrusted_org_refused_unless_opted_in():
    check_repo_id("mlx-community/Qwen2.5-0.5B-Instruct-4bit")
    with pytest.raises(UnsafeModelError):
        check_repo_id("random-person/cool-model")
    check_repo_id("random-person/cool-model", allow_untrusted_org=True)


@pytest.mark.parametrize("bad", ["../../etc", "a/b/c", "noslash", "org/na me", "org/x;rm -rf", "", "/abs/path"])
def test_malformed_repo_id_refused(bad):
    with pytest.raises(UnsafeModelError):
        check_repo_id(bad, allow_untrusted_org=True)


def test_size_limit():
    check_size(13 * 2**30)
    with pytest.raises(UnsafeModelError):
        check_size(15 * 2**30)
    check_size(15 * 2**30, force=True)


def test_load_of_missing_model_points_at_pull():
    with pytest.raises(ModelNotDownloadedError, match="lab models pull"):
        models.load("mlx-community/definitely-not-downloaded-xyz")
