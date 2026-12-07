from datetime import date

from lab.cli import main, new_experiment, slugify

DAY = date(2026, 12, 6)


def test_slugify_strips_punctuation_and_emoji():
    assert slugify("Does CoT help / small models?? 🤔") == "does-cot-help-small-models"


def test_slugify_long_and_hostile_input():
    s = slugify("why " * 50)
    assert len(s) <= 50 and not s.endswith("-") and not s.startswith("-")
    assert slugify("../../etc/passwd") == "etc-passwd"
    assert slugify("🤔🤔") == "experiment"


def test_new_experiment_scaffolds(tmp_path):
    p = new_experiment('Does "CoT" help?', root=tmp_path, today=DAY)
    assert p == tmp_path / "2026-12-06-does-cot-help"
    assert 'Does "CoT" help?' in (p / "README.md").read_text()
    assert (p / "config.yaml").exists() and (p / "run.py").exists() and (p / "results").is_dir()
    assert "{{" not in (p / "README.md").read_text() + (p / "run.py").read_text()


def test_same_question_twice_never_overwrites(tmp_path):
    a = new_experiment("Same?", root=tmp_path, today=DAY)
    (a / "README.md").write_text("my precious notes")
    b = new_experiment("Same?", root=tmp_path, today=DAY)
    c = new_experiment("Same?", root=tmp_path, today=DAY)
    assert b.name == "2026-12-06-same-2" and c.name == "2026-12-06-same-3"
    assert (a / "README.md").read_text() == "my precious notes"


def test_cli_smoke(capsys):
    assert main(["ls"]) == 0
    assert main(["models"]) == 0


def test_cli_site_builds(monkeypatch, tmp_path):
    from lab import site

    calls = []
    monkeypatch.setattr(site, "build_site", lambda *a, **k: calls.append(1) or [])
    assert main(["site"]) == 0 and calls == [1]
