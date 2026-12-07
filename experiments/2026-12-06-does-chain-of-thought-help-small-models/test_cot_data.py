import re

from data import gen_arithmetic


def test_deterministic_and_correct():
    a, b = gen_arithmetic(100, seed=0), gen_arithmetic(100, seed=0)
    assert a == b and len(a) == 100
    assert gen_arithmetic(100, seed=1) != a
    for ex in a:
        expr = re.fullmatch(r"What is (\(\d+ \+ \d+\) \* \d+ - \d+)\?", ex.prompt).group(1)
        x, y, z, w = map(int, re.findall(r"\d+", expr))
        assert ex.answer == str((x + y) * z - w)
