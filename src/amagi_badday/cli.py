"""amagi-badday command line. Exit codes: 0 no flags, 1 flags found, 2 usage/runtime error."""
from __future__ import annotations

import argparse
import sys
from typing import Optional
from urllib.parse import urljoin, urlparse

from . import __version__
from .report import has_flags, text_summary, write_html, write_json
from .runner import BadDayError, Options, normalize_url, run_sweep
from .scenarios import SCENARIOS, parse_scenarios


class UsageError(Exception):
    pass


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="amagi-badday",
        description="Load each page of a running web app, break its API responses (empty, 500, slow, "
        "401, long) one scenario at a time, screenshot every state into one HTML contact sheet, and "
        "flag blank pages, endless spinners and JS errors.",
        epilog="Exit codes: 0 no flags, 1 flags found, 2 usage or runtime error. "
        "Needs Chromium once: amagi-badday --install-browser",
    )
    p.add_argument("url", nargs="?", help="base URL of your running app, e.g. http://localhost:3000")
    p.add_argument("--install-browser", action="store_true",
                   help="download the Chromium build Playwright needs (one time), then exit")
    p.add_argument("--path", action="append", default=[], metavar="PATH",
                   help="page path to test, e.g. /dashboard (repeatable, or comma separated)")
    p.add_argument("--crawl", action="store_true", help="follow same-origin links from the start page(s)")
    p.add_argument("--max-pages", type=int, default=10, metavar="N", help="page cap for --crawl (default 10)")
    p.add_argument("--scenarios", default=",".join(SCENARIOS), metavar="LIST",
                   help="comma list of: %s (default: all)" % ",".join(SCENARIOS))
    p.add_argument("--slow-delay", type=float, default=10.0, metavar="S", help="delay for the slow scenario (default 10)")
    p.add_argument("--timeout", type=float, default=15.0, metavar="S", help="page load timeout (default 15)")
    p.add_argument("--settle", type=float, default=1.5, metavar="S",
                   help="extra wait after network is idle before judging the page (default 1.5)")
    p.add_argument("--viewport", default="1280x800", metavar="WxH", help="browser window size (default 1280x800)")
    p.add_argument("-o", "--output", default="badday-report.html", metavar="FILE",
                   help="HTML contact sheet to write (default badday-report.html)")
    p.add_argument("--json", dest="json_out", default=None, metavar="FILE", help="also write a JSON report")
    p.add_argument("--version", action="version", version="amagi-badday " + __version__)
    return p


def _parse_viewport(text: str) -> tuple:
    try:
        w, h = text.lower().split("x")
        w, h = int(w), int(h)
        if w < 200 or h < 200:
            raise ValueError
        return (w, h)
    except ValueError:
        raise UsageError("--viewport must look like 1280x800 (at least 200x200)")


def resolve_urls(base: str, paths: list) -> list:
    """Combine the base URL and --path values into absolute page URLs."""
    u = urlparse(base)
    if u.scheme not in ("http", "https") or not u.netloc:
        raise UsageError("url must start with http:// or https:// (got %r)" % base)
    flat: list = []
    for item in paths:
        flat.extend(x.strip() for x in item.split(",") if x.strip())
    if not flat:
        return [normalize_url(base)]
    root = "%s://%s/" % (u.scheme, u.netloc)
    out: list = []
    for path in flat:
        full = normalize_url(urljoin(root, path if path.startswith("/") else "/" + path))
        if full not in out:
            out.append(full)
    return out


def parse_args(argv: Optional[list] = None):
    """Parse and validate. Returns (args, urls, scenarios, options). Raises UsageError."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        if e.code in (0, None):
            raise
        raise UsageError("invalid arguments")
    if args.install_browser:
        return args, [], [], None
    if not args.url:
        raise UsageError("a url is required, e.g. amagi-badday http://localhost:3000")
    urls = resolve_urls(args.url, args.path)
    try:
        scenarios = parse_scenarios(args.scenarios)
    except ValueError as e:
        raise UsageError(str(e))
    if args.max_pages < 1:
        raise UsageError("--max-pages must be at least 1")
    if args.slow_delay < 0 or args.timeout <= 0 or args.settle < 0:
        raise UsageError("--slow-delay, --timeout and --settle must be positive numbers")
    opts = Options(slow_delay=args.slow_delay, timeout=args.timeout, settle=args.settle,
                   viewport=_parse_viewport(args.viewport))
    return args, urls, scenarios, opts


def main(argv: Optional[list] = None) -> int:
    try:
        args, urls, scenarios, opts = parse_args(argv)
        if args.install_browser:
            import subprocess
            return subprocess.call([sys.executable, "-m", "playwright", "install", "chromium"])
    except SystemExit as e:  # --help / --version
        return int(e.code or 0)
    except UsageError as e:
        print("amagi-badday: error: %s" % e, file=sys.stderr)
        return 2
    def progress(msg: str) -> None:
        print(msg, file=sys.stderr, flush=True)
    try:
        results = run_sweep(urls, scenarios, opts, args.max_pages if args.crawl else 0, progress)
    except BadDayError as e:
        print("amagi-badday: error: %s" % e, file=sys.stderr)
        return 2
    try:
        write_html(args.output, results, scenarios, args.url)
        if args.json_out:
            write_json(args.json_out, results, scenarios, args.url)
    except OSError as e:
        print("amagi-badday: error: could not write report: %s" % e, file=sys.stderr)
        return 2
    print(text_summary(results, scenarios))
    print("\nContact sheet: %s" % args.output)
    return 1 if has_flags(results) else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
