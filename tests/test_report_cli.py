import json

import pytest

from amagi_badday import cli
from amagi_badday.detect import Facts, Flag
from amagi_badday.report import has_flags, render_html, summarize, text_summary, to_dict, write_html, write_json
from amagi_badday.runner import ApiCall, Cell, PageResult, normalize_url, should_follow

SCEN = ["empty", "500"]


def sample():
    ok = PageResult("http://h/ok", "/ok", [ApiCall("GET", "http://h/api/a", 200, "application/json", "{}")])
    ok.cells = [Cell("baseline", [], "QUJD", "image/jpeg", Facts()), Cell("empty", [], "QUJD"), Cell("500", [], "QUJD")]
    bad = PageResult("http://h/<bad>", "/<bad>", [])
    bad.cells = [
        Cell("baseline", [], "QUJD"),
        Cell("empty", [Flag("spinner", "<script>x</script>"), Flag("pageerror", "boom")], "QUJD"),
        Cell("500", [], ""),
    ]
    return [ok, bad]


def test_summarize_counts():
    s = summarize(sample(), SCEN)
    assert s["pages"] == 2 and s["states"] == 3 and s["screenshots"] == 6
    assert s["flagged_cells"] == 1
    assert s["flags_by_kind"] == {"spinner": 1, "pageerror": 1}
    assert s["pages_without_api_calls"] == ["/<bad>"]


def test_html_is_self_contained_and_escaped():
    out = render_html(sample(), SCEN, "http://h")
    assert "data:image/jpeg;base64,QUJD" in out
    assert "<script>x</script>" not in out and "&lt;script&gt;x&lt;/script&gt;" in out
    assert "/&lt;bad&gt;" in out
    for word in ("baseline", "empty", "500", "no screenshot", "flagged"):
        assert word in out
    assert "src='http" not in out and 'src="http' not in out  # nothing fetched from outside


def test_json_roundtrip(tmp_path):
    p = tmp_path / "r.json"
    write_json(str(p), sample(), SCEN, "http://h")
    d = json.loads(p.read_text())
    assert d["tool"] == "amagi-badday" and d["summary"]["flagged_cells"] == 1
    assert d["pages"][1]["cells"][1]["flags"][0]["kind"] == "spinner"
    assert "QUJD" not in json.dumps(d)  # no image data in JSON


def test_write_html_file(tmp_path):
    p = tmp_path / "r.html"
    write_html(str(p), sample(), SCEN, "http://h")
    assert p.read_text(encoding="utf-8").startswith("<!doctype html>")


def test_has_flags_and_text_summary():
    assert has_flags(sample())
    assert not has_flags([sample()[0]])
    txt = text_summary(sample(), SCEN)
    assert "FLAG" in txt and "spinner" in txt and "6 screenshots, 1 flagged" in txt
    assert "No flags." in text_summary([sample()[0]], SCEN)
    assert to_dict([], SCEN, "u")["summary"]["pages"] == 0


def test_normalize_and_should_follow():
    assert normalize_url("http://h/a#top") == "http://h/a"
    o = "http://h:80"
    assert should_follow("http://h:80/x", o)
    assert not should_follow("http://other/x", o)
    assert not should_follow("mailto:a@b.c", o)
    assert not should_follow("http://h:80/file.pdf", o)


# ---- CLI argument parsing ----

def test_resolve_urls():
    assert cli.resolve_urls("http://localhost:3000", []) == ["http://localhost:3000"]
    got = cli.resolve_urls("http://localhost:3000/app", ["/a,b", "/a"])
    assert got == ["http://localhost:3000/a", "http://localhost:3000/b"]


def test_resolve_urls_rejects_non_http():
    with pytest.raises(cli.UsageError):
        cli.resolve_urls("localhost:3000", [])
    with pytest.raises(cli.UsageError):
        cli.resolve_urls("file:///etc/passwd", [])


def test_parse_args_defaults_and_overrides():
    args, urls, scen, opts = cli.parse_args(["http://x", "--scenarios", "empty,401", "--slow-delay", "2", "--viewport", "800x600"])
    assert scen == ["empty", "401"] and opts.slow_delay == 2 and opts.viewport == (800, 600)
    assert args.output == "badday-report.html" and not args.crawl and args.max_pages == 10


@pytest.mark.parametrize("argv", [
    ["http://x", "--scenarios", "nope"], ["http://x", "--viewport", "big"], ["http://x", "--max-pages", "0"],
    ["http://x", "--timeout", "0"], ["not-a-url"],
])
def test_parse_args_usage_errors(argv):
    with pytest.raises(cli.UsageError):
        cli.parse_args(argv)


def test_main_usage_error_exit_2(capsys):
    assert cli.main(["not-a-url"]) == 2
    assert "error" in capsys.readouterr().err
    assert cli.main([]) == 2
    assert "url is required" in capsys.readouterr().err
    assert cli.main(["--help"]) == 0


def test_main_exit_codes(monkeypatch, tmp_path, capsys):
    out = tmp_path / "o.html"
    monkeypatch.setattr(cli, "run_sweep", lambda *a, **k: sample())
    assert cli.main(["http://h", "-o", str(out), "--json", str(tmp_path / "o.json")]) == 1
    assert out.exists() and (tmp_path / "o.json").exists()
    monkeypatch.setattr(cli, "run_sweep", lambda *a, **k: [sample()[0]])
    assert cli.main(["http://h", "-o", str(out)]) == 0
    def boom(*a, **k):
        raise cli.BadDayError("nope")
    monkeypatch.setattr(cli, "run_sweep", boom)
    assert cli.main(["http://h", "-o", str(out)]) == 2
    assert "nope" in capsys.readouterr().err


def test_install_browser_flag_runs_playwright_install(monkeypatch):
    calls = []
    monkeypatch.setattr("subprocess.call", lambda argv: calls.append(argv) or 0)
    assert cli.main(["--install-browser"]) == 0
    assert calls[0][1:] == ["-m", "playwright", "install", "chromium"]
