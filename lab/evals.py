"""Eval runner: push examples through a model, score each output, report accuracy."""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Example:
    prompt: str
    answer: str


def score(output: str, answer: str) -> bool:
    """Decide whether the model's `output` counts as giving `answer`.

    TODO(you): write this (5-10 lines). It is the most important judgment call
    in the lab, because every accuracy number you ever report flows through it.

    Things to decide:
      * A chatty model says "The answer is 42." Is that correct for "42"?
      * "4200" contains "42". A plain `answer in output` would call that right.
      * With chain-of-thought the output is full of intermediate numbers
        ("17 + 26 = 43, then 43 * 3 = 129. Answer: 129"). Which number is THE answer?
      * Negative numbers: "-7" vs "7".
    Too strict and you punish a model for being wordy (you'd wrongly conclude
    chain-of-thought hurts). Too lenient and you reward lucky substrings.

    tests/test_score.py spells out the behaviour to aim for.
    """
    raise NotImplementedError("Write score() in lab/evals.py - see its docstring.")


def run_eval(gen: Callable[[str], str], examples: list[Example], scorer: Callable[[str, str], bool] | None = None) -> dict:
    """Returns accuracy, n, n_errors (generations that crashed) and one row per example.

    A crashed generation is counted wrong and the run continues (one bad sample must
    not lose a long run). But two things stop the run rather than produce a
    believable-looking 0%: a scorer that raises (that is a bug in the scorer), and
    every single generation failing (that is a broken setup, not a result).
    """
    scorer = scorer or score
    rows, n_errors = [], 0
    for ex in examples:
        try:
            output = gen(ex.prompt)
        except Exception as e:
            output, correct = f"<error: {type(e).__name__}: {e}>", False
            n_errors += 1
        else:
            correct = bool(scorer(output, ex.answer))
        rows.append({"prompt": ex.prompt, "answer": ex.answer, "output": output, "correct": correct})
    n = len(rows)
    if n and n_errors == n:
        raise RuntimeError(f"every generation failed ({n}/{n}); first error: {rows[0]['output']}")
    return {"accuracy": (sum(r["correct"] for r in rows) / n) if n else 0.0, "n": n, "n_errors": n_errors, "rows": rows}
