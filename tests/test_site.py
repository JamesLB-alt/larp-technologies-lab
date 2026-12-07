import re
from datetime import date

import pytest

from lab import site
from lab.site import QUESTION_FORM, build_site, parse_experiment, render_markdown

DONE = """# Does CoT help small models?

_Started 2026-12-06_

## Question
Does CoT help?

## Hypothesis
CoT helps the 1.5B model more than the 0.5B one.

## Results
![chart](results/accuracy.png)

{body}
"""
DRAFT = DONE.replace("CoT helps the 1.5B model more than the 0.5B one.", "TODO(you): What do you expect?")


def make(root, name, text, files=()):
    d = root / "experiments" / name
    (d / "results").mkdir(parents=True)
    (d / "README.md").write_text(text)
    for f in files:
        (d / "results" / f).write_bytes(b"x")
    return d


@pytest.fixture
def lab(tmp_path):
    return tmp_path


def test_parse_finished_experiment(lab):
    d = make(lab, "2026-12-06-does-cot-help", DONE.format(body="word " * 440))
    post = parse_experiment(d)
    assert post.slug == "2026-12-06-does-cot-help"
    assert post.title == "Does CoT help small models?"
    assert post.date == date(2026, 12, 6)
    assert post.read_minutes == 2
    assert "<h1" not in post.html  # title is rendered by the page, not twice
    assert "Started" not in post.html


def test_drafts_and_odd_folders_are_hidden(lab):
    assert parse_experiment(make(lab, "2026-12-06-draft", DRAFT)) is None
    assert parse_experiment(make(lab, "_template", DONE.format(body=""))) is None
    assert parse_experiment(make(lab, "Bad Name!", DONE.format(body=""))) is None
    assert parse_experiment(make(lab, "no-date-prefix", DONE.format(body=""))) is None


def test_raw_html_and_script_links_are_neutralised():
    html = render_markdown('<script>alert(1)</script> [a](javascript:alert(1)) [b](https://ok.example) [c](#x) ![i](data:text/html,x)')
    assert "<script" not in html and "&lt;script&gt;" in html
    assert "javascript:" not in html and "data:" not in html
    assert 'href="https://ok.example"' in html and 'href="#x"' in html


def test_build_site_end_to_end(lab):
    make(lab, "2026-12-01-older", DONE.format(body="Older post."), files=["accuracy.png", "rows.json"])
    make(lab, "2026-12-06-newer", DONE.format(body="Newer post."))
    make(lab, "2026-12-07-draft", DRAFT)
    out = lab / "site"
    posts = build_site(lab / "experiments", out)
    assert [p.slug for p in posts] == ["2026-12-06-newer", "2026-12-01-older"]

    index = (out / "index.html").read_text()
    assert index.index("2026-12-06-newer") < index.index("2026-12-01-older")
    assert "2026-12-07-draft" not in index
    assert "DEC 06, 2026" in index and "LARP Technologies Lab" in index

    older = out / "posts" / "2026-12-01-older"
    assert "Older post." in (older / "index.html").read_text()
    assert (older / "results" / "accuracy.png").exists()
    assert not (older / "results" / "rows.json").exists()  # raw model outputs are not published
    for asset in ("style.css", "sphere.js", "logo.svg", "vercel.json"):
        assert (out / asset).exists()


def test_every_page_is_self_contained_and_locked_down(lab):
    make(lab, "2026-12-06-x", DONE.format(body="x"))
    out = lab / "site"
    build_site(lab / "experiments", out)
    for page in out.rglob("*.html"):
        text = page.read_text()
        assert "Content-Security-Policy" in text and "script-src 'self'" in text
        assert not re.search(r'src="(https?:)?//', text), page  # no outside scripts/fonts/images/trackers
        for href in re.findall(r'href="((?:https?:)?//[^"]*)"', text):
            assert href in (QUESTION_FORM, site.SOURCE_URL), href  # the only two outside links the site makes
        assert "<script>" not in text  # no inline script; the sphere lives in sphere.js


def test_empty_log_has_a_friendly_message(lab):
    (lab / "experiments").mkdir()
    build_site(lab / "experiments", lab / "site")
    assert "No finished experiments yet" in (lab / "site" / "index.html").read_text()


def test_rebuild_drops_unpublished_posts(lab):
    d = make(lab, "2026-12-06-x", DONE.format(body="x"))
    out = lab / "site"
    build_site(lab / "experiments", out)
    (d / "README.md").write_text(DRAFT)
    build_site(lab / "experiments", out)
    assert not (out / "posts" / "2026-12-06-x").exists()


def test_refuses_to_wipe_a_folder_it_did_not_make(lab):
    (lab / "experiments").mkdir()
    precious = lab / "precious"
    precious.mkdir()
    (precious / "thesis.docx").write_text("do not delete")
    with pytest.raises(RuntimeError, match="not a LARP site"):
        build_site(lab / "experiments", precious)
    assert (precious / "thesis.docx").exists()


def test_symlinked_chart_is_not_followed(lab, tmp_path_factory):
    secret = tmp_path_factory.mktemp("outside") / "secret.png"
    secret.write_bytes(b"secret")
    d = make(lab, "2026-12-06-x", DONE.format(body="x"))
    (d / "results" / "accuracy.png").symlink_to(secret)
    build_site(lab / "experiments", lab / "site")
    assert not (lab / "site" / "posts" / "2026-12-06-x" / "results" / "accuracy.png").exists()


def test_research_and_log_are_their_own_pages(lab):
    for day in range(1, 6):
        make(lab, f"2026-12-0{day}-post-{day}", DONE.format(body=f"Post {day}."))
    out = lab / "site"
    build_site(lab / "experiments", out)

    log = (out / "log.html").read_text()
    for day in range(1, 6):
        assert f"posts/2026-12-0{day}-post-{day}/index.html" in log
    assert log.index("post-5") < log.index("post-1")
    assert 'class="active" href="log.html"' in log

    research = (out / "research.html").read_text()
    assert "Interpretability" in research and 'class="active" href="research.html"' in research

    index = (out / "index.html").read_text()
    assert index.count("posts/2026-12-0") == 3  # homepage previews only the latest three
    assert 'href="log.html"' in index and 'href="research.html"' in index

    post = (out / "posts" / "2026-12-05-post-5" / "index.html").read_text()
    assert 'href="../../log.html"' in post


def test_empty_log_page_is_friendly(lab):
    (lab / "experiments").mkdir()
    build_site(lab / "experiments", lab / "site")
    assert "No finished experiments yet" in (lab / "site" / "log.html").read_text()


def test_vercel_headers_lock_the_site_down(lab):
    import json

    (lab / "experiments").mkdir()
    build_site(lab / "experiments", lab / "site")
    headers = {h["key"]: h["value"] for h in json.loads((lab / "site" / "vercel.json").read_text())["headers"][0]["headers"]}
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_nav_font_is_self_hosted_with_its_license(lab):
    (lab / "experiments").mkdir()
    out = lab / "site"
    build_site(lab / "experiments", out)
    assert (out / "fonts" / "SpaceMono-Regular.ttf").stat().st_size > 50_000
    assert "SIL Open Font License" in (out / "fonts" / "SpaceMono-OFL.txt").read_text()
    css = (out / "style.css").read_text()
    assert 'url("fonts/SpaceMono-Regular.ttf")' in css and "googleapis" not in css


def test_ask_links_follow_the_switch(lab, monkeypatch):
    from lab import site

    (lab / "experiments").mkdir()
    out = lab / "site"
    build_site(lab / "experiments", out)  # switched off: no trace of the form anywhere
    for page in ("index.html", "log.html", "research.html"):
        text = (out / page).read_text()
        assert "docs.google.com" not in text and 'ask-button' not in text and 'class="ask"' not in text and "Ask a question" not in text, page
    assert "(04) FAQ" in (out / "index.html").read_text()

    monkeypatch.setattr(site, "ASK_ENABLED", True)
    build_site(lab / "experiments", out)
    for page in ("index.html", "log.html", "research.html"):
        text = (out / page).read_text()
        links = re.findall(r'<a [^>]*href="' + re.escape(QUESTION_FORM) + '"[^>]*>', text)
        assert links, page
        for a in links:
            assert 'rel="noopener noreferrer"' in a and 'target="_blank"' in a
    index = (out / "index.html").read_text()
    assert "Ask the lab" in index and "(05) FAQ" in index


def test_deploy_ignores_secret_and_local_files(lab):
    (lab / "experiments").mkdir()
    build_site(lab / "experiments", lab / "site")
    ignored = (lab / "site" / ".vercelignore").read_text().split()
    assert ".env*" in ignored and ".larp-site" in ignored


def _interactive(d, files):
    i = d / "interactive"
    i.mkdir()
    for name, data in files.items():
        (i / name).write_bytes(data)
    return i


def test_lab_page_built_and_linked_when_experiment_has_lab_js(lab):
    d = make(lab / "x", "2026-12-07-nozzle", DONE.format(body=""), files=["accuracy.png"])
    _interactive(d, {"lab.js": b"import './physics.js';", "physics.js": b"export const a = 1;",
                     "surrogate.json": b"{}", "lab.css": b".x{}"})
    build_site(lab / "x" / "experiments", lab / "site")
    post = lab / "site" / "posts" / "2026-12-07-nozzle"
    page = (post / "lab.html").read_text()
    assert 'type="module" src="lab.js"' in page
    assert 'href="lab.css"' in page and "../../style.css" in page
    assert "Content-Security-Policy" in page and "script-src 'self';" in page
    assert "Does CoT help?" in page  # the report is on the page
    assert '<canvas' in page
    assert 'href="lab.html"' in (post / "index.html").read_text()
    assert sorted(p.name for p in post.iterdir() if p.is_file()) == [
        "index.html", "lab.css", "lab.html", "lab.js", "physics.js", "surrogate.json"]


def test_no_lab_page_without_lab_js(lab):
    d = make(lab / "x", "2026-12-07-nozzle", DONE.format(body=""))
    _interactive(d, {"physics.js": b"export const a = 1;"})
    build_site(lab / "x" / "experiments", lab / "site")
    post = lab / "site" / "posts" / "2026-12-07-nozzle"
    assert not (post / "lab.html").exists() and not (post / "physics.js").exists()
    assert "lab.html" not in (post / "index.html").read_text()


def test_only_whitelisted_interactive_files_are_published(lab, tmp_path_factory):
    d = make(lab / "x", "2026-12-07-nozzle", DONE.format(body=""))
    i = _interactive(d, {"lab.js": b"", "evil.html": b"<script>", "pic.svg": b"<svg onload=x>",
                         "notes.md": b"private", "run.py": b"import os",
                         ".secrets.json": b'{"token": "nope"}', "._lab.js": b"", ".env.json": b"{}"})
    (i / "sub").mkdir()
    (i / "sub" / "x.js").write_bytes(b"")
    secret = tmp_path_factory.mktemp("outside") / "secret.json"
    secret.write_text('{"token": "nope"}')
    (i / "linked.json").symlink_to(secret)
    build_site(lab / "x" / "experiments", lab / "site")
    post = lab / "site" / "posts" / "2026-12-07-nozzle"
    assert sorted(p.name for p in post.rglob("*") if p.is_file()) == ["index.html", "lab.html", "lab.js"]


def test_oversized_interactive_folder_is_refused(lab):
    d = make(lab / "x", "2026-12-07-nozzle", DONE.format(body=""))
    _interactive(d, {"lab.js": b"", "big.json": b"0" * (1024 * 1024 + 1)})
    with pytest.raises(ValueError, match="1 MB"):
        build_site(lab / "x" / "experiments", lab / "site")


def test_every_page_links_to_the_source_code_safely(lab):
    make(lab, "2026-12-06-x", DONE.format(body="x"))
    out = lab / "site"
    build_site(lab / "experiments", out)
    assert site.SOURCE_URL == "https://github.com/JamesLB-alt/larp-technologies-lab"
    for page in out.rglob("*.html"):
        links = re.findall(r'<a [^>]*href="' + re.escape(site.SOURCE_URL) + '"[^>]*>', page.read_text())
        assert links, page
        for a in links:
            assert 'rel="noopener noreferrer"' in a and 'target="_blank"' in a


def test_faq_says_anyone_can_contribute_and_links_to_the_code(lab):
    make(lab, "2026-12-06-x", DONE.format(body="x"))
    out = lab / "site"
    build_site(lab / "experiments", out)
    index = (out / "index.html").read_text()
    faq = index[index.index('id="faq"'):]
    m = re.search(r"<details><summary>Can I contribute\?</summary><p>(.*?)</p></details>", faq)
    assert m, "contribute question missing from the FAQ"
    assert m.group(1).startswith("Absolutely!")
    assert f'<a href="{site.SOURCE_URL}" target="_blank" rel="noopener noreferrer">' in m.group(1)
