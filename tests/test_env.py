import os
import sys

import lab


def test_python_is_312():
    assert sys.version_info[:2] == (3, 12)


def test_hf_cache_inside_repo():
    assert os.environ["HF_HOME"] == str(lab.CACHE_DIR)
    assert str(lab.LAB_ROOT) in os.environ["HF_HOME"]


def test_running_from_venv():
    assert sys.prefix.startswith(str(lab.LAB_ROOT / ".venv"))


def test_telemetry_disabled():
    assert os.environ["HF_HUB_DISABLE_TELEMETRY"] == "1"
