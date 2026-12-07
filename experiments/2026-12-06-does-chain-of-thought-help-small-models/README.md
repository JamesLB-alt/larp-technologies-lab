# Does chain-of-thought help small models?

_Started 2026-12-06_

## Question
Does chain-of-thought help small models?

## Hypothesis
TODO(you): What do you expect to happen, and why? Write it BEFORE running anything.
A hypothesis you can't be wrong about isn't one.

## Setup
- Models: Qwen2.5-0.5B and Qwen2.5-1.5B (Instruct, 4-bit, MLX), both run locally.
- Data: 100 generated 3-step problems like `What is (17 + 26) * 3 - 9?` (`data.py`, seed 0).
- What is being compared: the same problems asked two ways - "answer with only the number" (direct)
  vs "think step by step, then `Answer: <number>`" (chain-of-thought). 2 models x 2 styles = 4 runs.
- How it is scored: `score()` in `lab/evals.py` - TODO(you), write it first.

## Results
Run `uv run python experiments/2026-12-06-does-chain-of-thought-help-small-models/run.py`, then paste the table / link the chart from `results/`.

## What surprised me
TODO(you): The most valuable section. What didn't match the hypothesis? What would you try next?
