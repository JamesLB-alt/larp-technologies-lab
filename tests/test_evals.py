from lab.evals import Example, run_eval

exact = lambda o, a: o.strip() == a
EX = [Example("1+1", "2"), Example("2+2", "4"), Example("3+3", "6"), Example("4+4", "8")]


def test_accuracy_math():
    answers = {"1+1": "2", "2+2": "4", "3+3": "7", "4+4": " 8 "}
    r = run_eval(lambda p: answers[p], EX, scorer=exact)
    assert r["n"] == 4 and r["accuracy"] == 0.75
    assert [row["correct"] for row in r["rows"]] == [True, True, False, True]
    assert r["rows"][2] == {"prompt": "3+3", "answer": "6", "output": "7", "correct": False}


def test_empty_output_is_wrong_not_a_crash():
    r = run_eval(lambda p: "", EX, scorer=exact)
    assert r["accuracy"] == 0.0


def test_no_examples():
    assert run_eval(lambda p: "x", [], scorer=exact) == {"accuracy": 0.0, "n": 0, "rows": []}


def test_generator_error_marks_row_wrong_and_continues():
    def gen(p):
        if p == "2+2":
            raise RuntimeError("boom")
        return {"1+1": "2", "3+3": "6", "4+4": "8"}[p]

    r = run_eval(gen, EX, scorer=exact)
    assert r["accuracy"] == 0.75
    assert r["rows"][1]["output"].startswith("<error: ") and r["rows"][1]["correct"] is False


def test_scorer_error_marks_row_wrong():
    def bad(o, a):
        raise ValueError("nope")

    assert run_eval(lambda p: "2", EX[:1], scorer=bad)["accuracy"] == 0.0
