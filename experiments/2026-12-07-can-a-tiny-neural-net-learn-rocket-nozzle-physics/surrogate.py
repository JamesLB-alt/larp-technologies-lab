"""A tiny neural network that learns to imitate the nozzle simulation (an AI "surrogate").

It never sees the equations, only (inputs, answer) examples. Inputs and the target are
standardised (mean 0, std 1) using the training data's statistics, which makes training
much easier for a small network; predict() undoes that automatically.
"""
from dataclasses import dataclass

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
import numpy as np

_ACTIVATIONS = {"tanh": nn.Tanh, "relu": nn.ReLU}


def _mlp(n_in: int, hidden: int, activation: str) -> nn.Module:
    act = _ACTIVATIONS[activation]
    return nn.Sequential(nn.Linear(n_in, hidden), act(), nn.Linear(hidden, hidden), act(), nn.Linear(hidden, 1))


@dataclass
class Surrogate:
    model: nn.Module
    x_mean: np.ndarray
    x_std: np.ndarray
    y_mean: float
    y_std: float

    def predict(self, X: np.ndarray) -> np.ndarray:
        xs = mx.array(((X - self.x_mean) / self.x_std).astype(np.float32))
        out = np.array(self.model(xs)).reshape(-1)
        return out * self.y_std + self.y_mean

    def to_json(self, reference_X: np.ndarray) -> dict:
        """Everything a browser needs to run this exact network, plus reference predictions to check it."""
        layers = [{"W": np.array(m.weight).tolist(), "b": np.array(m.bias).tolist()}
                  for m in self.model.layers if isinstance(m, nn.Linear)]
        activation = next(name for name, cls in _ACTIVATIONS.items()
                          if any(isinstance(m, cls) for m in self.model.layers))
        return {
            "activation": activation,
            "layers": layers,
            "x_mean": np.asarray(self.x_mean, dtype=float).tolist(),
            "x_std": np.asarray(self.x_std, dtype=float).tolist(),
            "y_mean": float(self.y_mean),
            "y_std": float(self.y_std),
            "reference": {"X": np.asarray(reference_X, dtype=float).tolist(),
                          "pred": self.predict(reference_X).astype(float).tolist()},
        }


def train(X: np.ndarray, y: np.ndarray, hidden: int = 32, activation: str = "tanh",
          steps: int = 3000, lr: float = 1e-2, seed: int = 0) -> Surrogate:
    """Full-batch Adam on mean squared error. Seconds on an M-series Mac for a few thousand rows."""
    if activation not in _ACTIVATIONS:
        raise ValueError(f"activation must be one of {sorted(_ACTIVATIONS)}, got {activation!r}")
    x_mean, x_std = X.mean(axis=0), X.std(axis=0) + 1e-8
    y_mean, y_std = float(y.mean()), float(y.std()) + 1e-8
    xs = mx.array(((X - x_mean) / x_std).astype(np.float32))
    ys = mx.array(((y - y_mean) / y_std).astype(np.float32)).reshape(-1, 1)

    mx.random.seed(seed)
    model = _mlp(X.shape[1], hidden, activation)
    opt = optim.Adam(learning_rate=lr)
    loss_and_grad = nn.value_and_grad(model, lambda m, a, b: nn.losses.mse_loss(m(a), b))
    for _ in range(steps):
        _, grads = loss_and_grad(model, xs, ys)
        opt.update(model, grads)
        mx.eval(model.parameters(), opt.state)
    return Surrogate(model, x_mean, x_std, y_mean, y_std)
