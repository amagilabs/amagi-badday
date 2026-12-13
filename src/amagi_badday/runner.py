"""Drive Chromium with Playwright: record API calls, replay with broken responses, screenshot."""
from __future__ import annotations

import base64
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Optional
from urllib.parse import urldefrag, urljoin, urlparse

from .detect import FACTS_JS, Facts, Flag, classify, is_console_noise
from .scenarios import build_mock

API_TYPES = ("fetch", "xhr")
MAX_BODY = 200_000
_SKIP_EXT = (".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".zip", ".css", ".js", ".ico", ".xml", ".mp4")


class BadDayError(Exception):
    """Runtime problem the CLI reports with exit code 2."""


@dataclass
class ApiCall:
    method: str
    url: str
    status: int
    content_type: str
    body: str

    def to_dict(self) -> dict:
        return {
            "method": self.method,
            "url": self.url,
            "status": self.status,
            "content_type": self.content_type,
            "body_bytes": len(self.body),
        }


@dataclass
class Cell:
    scenario: str  # "baseline" or a scenario name
    flags: list = field(default_factory=list)
    screenshot_b64: str = ""
    mime: str = "image/jpeg"
    facts: Facts = field(default_factory=Facts)
    broken_calls: int = 0


@dataclass
class PageResult:
    url: str
    path: str
    api_calls: list = field(default_factory=list)
    cells: list = field(default_factory=list)  # baseline first


@dataclass
class Options:
    slow_delay: float = 10.0
    timeout: float = 15.0
    settle: float = 1.5
    viewport: tuple = (1280, 800)
    min_text: int = 10
    jpeg_quality: int = 70


def normalize_url(url: str) -> str:
    return urldefrag(url)[0]


def should_follow(link: str, origin: str) -> bool:
    link = normalize_url(link)
    p = urlparse(link)
    if p.scheme not in ("http", "https"):
        return False
    if "%s://%s" % (p.scheme, p.netloc) != origin:
        return False
    if p.path.lower().endswith(_SKIP_EXT):
        return False
    return True


def origin_of(url: str) -> str:
    p = urlparse(url)
    return "%s://%s" % (p.scheme, p.netloc)


def _launch(pw):
    try:
        return pw.chromium.launch()
    except Exception as exc:  # playwright raises a plain Error with install hint
        msg = str(exc)
        if "Executable doesn't exist" in msg or "playwright install" in msg:
            raise BadDayError("Chromium is not installed for Playwright. Run: amagi-badday --install-browser") from exc
        raise BadDayError("could not start Chromium: %s" % msg.splitlines()[0]) from exc


def _settle(page, opts: Options, extra: float = 0.0) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=(opts.timeout + extra) * 1000)
    except Exception:
        pass
    page.wait_for_timeout(int(opts.settle * 1000))


def _visit(browser, url: str, opts: Options, handler_factory=None):
    """Load `url` in a fresh context. Returns (facts, screenshot bytes, api calls, broken count)."""
    context = browser.new_context(viewport={"width": opts.viewport[0], "height": opts.viewport[1]})
    page = context.new_page()
    page_errors: list = []
    console_errors: list = []
    calls: list = []
    page.on("pageerror", lambda e: page_errors.append(getattr(e, "message", None) or str(e)))
    page.on(
        "console",
        lambda m: console_errors.append(m.text) if m.type == "error" and not is_console_noise(m.text) else None,
    )

    def on_response(resp):
        try:
            req = resp.request
            if req.resource_type not in API_TYPES:
                return
            try:
                body = resp.text()[:MAX_BODY]
            except Exception:
                body = ""
            calls.append(
                ApiCall(req.method, normalize_url(req.url), resp.status, resp.headers.get("content-type", ""), body)
            )
        except Exception:
            pass

    broken = [0]
    if handler_factory is None:
        page.on("response", on_response)
    else:
        handler = handler_factory(page, broken)
        page.route("**/*", handler)

    load_error: Optional[str] = None
    try:
        extra = opts.slow_delay if handler_factory is not None else 0.0
        page.goto(url, wait_until="domcontentloaded", timeout=(opts.timeout + extra) * 1000)
        _settle(page, opts, extra)
    except Exception as exc:
        load_error = str(exc).splitlines()[0][:200]
    try:
        raw = page.evaluate(FACTS_JS)
        facts = Facts.from_js(raw, page_errors, console_errors)
    except Exception:
        facts = Facts(page_errors=page_errors, console_errors=console_errors)
        load_error = load_error or "could not read the page"
    facts.load_error = load_error
    try:
        shot = page.screenshot(type="jpeg", quality=opts.jpeg_quality)
    except Exception:
        shot = b""
    context.close()
    return facts, shot, calls, broken[0]


def _handler_factory(scenario: str, recorded: dict, opts: Options) -> Callable:
    def factory(page, broken):
        def handler(route, request):
            if request.resource_type not in API_TYPES:
                return route.continue_()
            call = recorded.get((request.method, normalize_url(request.url)))
            if call is None:
                return route.continue_()
            broken[0] += 1
            mock = build_mock(scenario, call.content_type, call.body)
            if mock is None:  # slow: real response, late
                resp = route.fetch()
                page.wait_for_timeout(int(opts.slow_delay * 1000))
                return route.fulfill(response=resp)
            return route.fulfill(status=mock.status, content_type=mock.content_type, body=mock.body)

        return handler

    return factory


def crawl(browser, start_urls: list, max_pages: int, opts: Options) -> list:
    """Same-origin link crawl, breadth first, capped at max_pages."""
    origin = origin_of(start_urls[0])
    seen = [normalize_url(u) for u in start_urls]
    queue = deque(seen)
    out: list = []
    context = browser.new_context(viewport={"width": opts.viewport[0], "height": opts.viewport[1]})
    page = context.new_page()
    while queue and len(out) < max_pages:
        url = queue.popleft()
        out.append(url)
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=opts.timeout * 1000)
            _settle(page, opts)
            hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
        except Exception:
            continue
        for href in hrefs:
            href = normalize_url(urljoin(url, href))
            if href not in seen and should_follow(href, origin):
                seen.append(href)
                queue.append(href)
    context.close()
    return out


def run_sweep(
    urls: list,
    scenarios: list,
    opts: Options,
    crawl_pages: int = 0,
    progress: Optional[Callable[[str], None]] = None,
) -> list:
    """Run baseline + each scenario for every page. Returns a list of PageResult."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover
        raise BadDayError("Playwright is not installed (pip install playwright)") from exc
    say = progress or (lambda s: None)
    results: list = []
    with sync_playwright() as pw:
        browser = _launch(pw)
        try:
            if crawl_pages:
                say("crawling from %s (cap %d pages)" % (urls[0], crawl_pages))
                urls = crawl(browser, urls, crawl_pages, opts)
            for url in urls:
                say("page %s" % url)
                res = PageResult(url=url, path=urlparse(url).path or "/")
                facts, shot, calls, _ = _visit(browser, url, opts)
                res.api_calls = calls
                base = Cell("baseline", classify(facts, None, opts.min_text), _b64(shot), "image/jpeg", facts)
                res.cells.append(base)
                recorded = {(c.method, c.url): c for c in calls}
                for sc in scenarios:
                    f, s, _, nbroken = _visit(browser, url, opts, _handler_factory(sc, recorded, opts))
                    flags = classify(f, facts, opts.min_text)
                    res.cells.append(Cell(sc, flags, _b64(s), "image/jpeg", f, nbroken))
                results.append(res)
        finally:
            browser.close()
    if results and all(r.cells[0].facts.load_error for r in results):
        raise BadDayError("could not load any page: %s" % results[0].cells[0].facts.load_error)
    return results


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")
