"""End-to-end: the real tool and real Chromium against the fixture app in examples/."""
import importlib.util
import json
import pathlib

import pytest

from amagi_badday import cli

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _chromium_ok():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            pw.chromium.launch().close()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _chromium_ok(), reason="Chromium not installed: run `python -m playwright install chromium`"
)


@pytest.fixture(scope="module")
def app():
    spec = importlib.util.spec_from_file_location("fixture_server", ROOT / "examples" / "fixture_app" / "server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    server, base = mod.start(0)
    yield base
    server.shutdown()


@pytest.fixture(scope="module")
def sweep(app, tmp_path_factory):
    d = tmp_path_factory.mktemp("sweep")
    html, js = d / "r.html", d / "r.json"
    code = cli.main([app, "--path", "/fragile", "--path", "/blank", "--path", "/robust",
                     "--slow-delay", "1", "--settle", "0.4", "--timeout", "8",
                     "-o", str(html), "--json", str(js)])
    return code, html, json.loads(js.read_text())


def flags_for(report, path):
    page = next(p for p in report["pages"] if p["path"] == path)
    return {c["scenario"]: [f["kind"] for f in c["flags"]] for c in page["cells"]}


def test_exit_code_1_when_flags(sweep):
    assert sweep[0] == 1


def test_fragile_page_flagged(sweep):
    f = flags_for(sweep[2], "/fragile")
    assert f["baseline"] == []
    for sc in ("empty", "500", "401"):
        assert "spinner" in f[sc] and "pageerror" in f[sc], sc
    assert f["long"] == ["overflow"]
    assert f["slow"] == []  # slow but correct is fine


def test_blank_page_flagged(sweep):
    f = flags_for(sweep[2], "/blank")
    assert f["baseline"] == [] and f["slow"] == [] and f["long"] == []
    for sc in ("empty", "500", "401"):
        assert f[sc] == ["blank"], sc


def test_robust_page_not_flagged(sweep):
    assert all(v == [] for v in flags_for(sweep[2], "/robust").values())


def test_api_calls_recorded_and_broken(sweep):
    page = next(p for p in sweep[2]["pages"] if p["path"] == "/robust")
    assert page["api_calls"][0]["url"].endswith("/api/items") and page["api_calls"][0]["status"] == 200
    assert all(c["calls_broken"] == 1 for c in page["cells"][1:])


def test_html_sheet_has_all_screenshots(sweep):
    text = sweep[1].read_text(encoding="utf-8")
    assert text.count("data:image/jpeg;base64,") == 18
    assert "spinner" in text and "blank" in text


def test_only_robust_page_exit_0_and_crawl(app, tmp_path):
    code = cli.main([app + "/robust", "--scenarios", "empty,500,401", "--settle", "0.3", "-o", str(tmp_path / "a.html")])
    assert code == 0


def test_crawl_finds_linked_pages(app, tmp_path):
    js = tmp_path / "c.json"
    cli.main([app, "--crawl", "--max-pages", "4", "--scenarios", "empty", "--settle", "0.2",
              "-o", str(tmp_path / "c.html"), "--json", str(js)])
    paths = sorted(p["path"] for p in json.loads(js.read_text())["pages"])
    assert paths == ["/", "/blank", "/fragile", "/robust"]


def test_unreachable_app_exit_2(tmp_path, capsys):
    code = cli.main(["http://127.0.0.1:1", "--scenarios", "empty", "--timeout", "3", "-o", str(tmp_path / "x.html")])
    assert code == 2
    assert "could not load any page" in capsys.readouterr().err
