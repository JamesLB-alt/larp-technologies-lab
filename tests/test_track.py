from lab.track import list_runs, log_run


def test_log_and_list_newest_first(tmp_path):
    db = tmp_path / "runs.db"
    a = log_run("x", {"model": "m1"}, {"accuracy": 0.5}, db=db)
    b = log_run("y", {"model": "m2"}, {"accuracy": 0.7}, db=db)
    runs = list_runs(db=db)
    assert [r["run_id"] for r in runs] == [b, a]
    assert len(a) == 8 and a != b
    assert db.exists()


def test_filter_and_roundtrip(tmp_path):
    db = tmp_path / "runs.db"
    log_run("x", {"nested": {"k": [1, 2]}}, {"accuracy": 0.25, "n": 4}, db=db)
    log_run("y", {}, {}, db=db)
    (run,) = list_runs("x", db=db)
    assert run["experiment"] == "x"
    assert run["config"] == {"nested": {"k": [1, 2]}}
    assert run["metrics"] == {"accuracy": 0.25, "n": 4}
    assert "T" in run["created_at"]


def test_list_on_missing_db_is_empty(tmp_path):
    assert list_runs(db=tmp_path / "nope.db") == []


def test_experiment_name_is_not_sql(tmp_path):
    db = tmp_path / "runs.db"
    log_run("x'; DROP TABLE runs; --", {}, {}, db=db)
    assert len(list_runs(db=db)) == 1
