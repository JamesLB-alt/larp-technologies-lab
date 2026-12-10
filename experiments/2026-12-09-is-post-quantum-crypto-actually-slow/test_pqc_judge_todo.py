"""What any sensible matters() must do. xfail until you write it; then they must pass."""
import pytest

import judge
from judge import matters

todo = pytest.mark.xfail(raises=NotImplementedError, strict=False, reason="TODO(you): judge.matters")


@todo
def test_pqc_no_extra_cost_does_not_matter():
    assert matters(0.0, 0) is False


@todo
def test_pqc_a_second_and_a_megabyte_matters():
    assert matters(1_000_000.0, 1_000_000) is True


@todo
def test_pqc_returns_a_real_bool():
    assert isinstance(matters(5.0, 500), bool)


def test_pqc_todo_message_names_matters():
    try:
        judge.matters(0.0, 0)
    except NotImplementedError as e:
        assert "judge.matters" in str(e)
        return
    pytest.skip("judge.matters is written, so the 'not written yet' check no longer applies")
