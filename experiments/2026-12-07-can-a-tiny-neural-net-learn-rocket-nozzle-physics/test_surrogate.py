import numpy as np
import pytest

from surrogate import train


def _toy(n, seed):
    rng = np.random.default_rng(seed)
    X = rng.uniform(-2, 2, (n, 2)).astype(np.float32)
    return X, (np.sin(X[:, 0]) + 0.5 * X[:, 1]).astype(np.float32)


def test_learns_a_smooth_function():
    X, y = _toy(2000, 0)
    Xt, yt = _toy(500, 1)
    m = train(X, y, steps=1500)
    assert np.sqrt(np.mean((m.predict(Xt) - yt) ** 2)) < 0.05


def test_predict_shape_and_determinism():
    X, y = _toy(300, 0)
    a, b = train(X, y, steps=50, seed=3), train(X, y, steps=50, seed=3)
    assert a.predict(X).shape == (300,)
    assert np.array_equal(a.predict(X), b.predict(X))


def test_rejects_unknown_activation():
    X, y = _toy(10, 0)
    with pytest.raises(ValueError):
        train(X, y, activation="sigmoid", steps=1)


def _forward_from_json(d, X):
    act = np.tanh if d["activation"] == "tanh" else (lambda v: np.maximum(v, 0))
    h = (X - np.array(d["x_mean"])) / np.array(d["x_std"])
    for i, layer in enumerate(d["layers"]):
        h = h @ np.array(layer["W"]).T + np.array(layer["b"])
        if i < len(d["layers"]) - 1:
            h = act(h)
    return h.reshape(-1) * d["y_std"] + d["y_mean"]


def test_to_json_round_trips_predictions():
    import json
    X, y = _toy(200, 0)
    m = train(X, y, steps=50)
    d = json.loads(json.dumps(m.to_json(X[:10])))  # must survive real JSON
    assert len(d["layers"]) == 3
    assert np.allclose(_forward_from_json(d, X), m.predict(X), atol=1e-5)
    assert np.allclose(d["reference"]["pred"], m.predict(X[:10]), atol=1e-6)
    assert np.allclose(d["reference"]["X"], X[:10])
