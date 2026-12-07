"""Three-step arithmetic problems, e.g. "What is (17 + 26) * 3 - 9?" -> "120"."""
import random

from lab.evals import Example


def gen_arithmetic(n: int, seed: int = 0) -> list[Example]:
    rng = random.Random(seed)
    examples = []
    for _ in range(n):
        a, b, c, d = rng.randint(10, 99), rng.randint(10, 99), rng.randint(2, 9), rng.randint(1, 99)
        examples.append(Example(f"What is ({a} + {b}) * {c} - {d}?", str((a + b) * c - d)))
    return examples
