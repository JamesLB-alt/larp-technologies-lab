"""What matters() must do: more than 1 ms of extra CPU, or more than 1 KB of extra bytes, per handshake."""
import pytest

import judge
from judge import matters


def test_pqc_no_extra_cost_does_not_matter():
    assert matters(0.0, 0) is False


def test_pqc_a_second_and_a_megabyte_matters():
    assert matters(1_000_000.0, 1_000_000) is True


def test_pqc_returns_a_real_bool():
    assert isinstance(matters(5.0, 500), bool)


def test_pqc_cpu_threshold_is_over_1_ms():
    assert matters(1000.0, 0) is False   # exactly 1 ms: not "over"
    assert matters(1000.1, 0) is True


def test_pqc_bytes_threshold_is_over_1_kb():
    assert matters(0.0, 1000) is False   # exactly 1 KB: not "over"
    assert matters(0.0, 1001) is True


def test_pqc_either_one_is_enough():
    assert matters(5000.0, 10) is True and matters(10.0, 5000) is True


def test_pqc_faster_and_smaller_never_matters():
    assert matters(-500.0, -200) is False


def test_pqc_todo_message_names_matters():
    try:
        judge.matters(0.0, 0)
    except NotImplementedError as e:
        assert "judge.matters" in str(e)
        return
    pytest.skip("judge.matters is written, so the 'not written yet' check no longer applies")
