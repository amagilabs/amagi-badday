"""HTML contact sheet and JSON report."""
from __future__ import annotations

import html
import json
from collections import Counter

from . import __version__


def summarize(results: list, scenarios: list) -> dict:
    kinds: Counter = Counter()
    flagged = 0
    cells = 0
    for r in results:
        for c in r.cells:
            cells += 1
            if c.flags:
                flagged += 1
            for f in c.flags:
                kinds[f.kind] += 1
    return {
        "pages": len(results),
        "states": 1 + len(scenarios),
        "screenshots": cells,
        "flagged_cells": flagged,
        "flags_by_kind": dict(kinds),
        "pages_without_api_calls": [r.path for r in results if not r.api_calls],
    }


def to_dict(results: list, scenarios: list, base_url: str) -> dict:
    return {
        "tool": "amagi-badday",
        "version": __version__,
        "base_url": base_url,
        "scenarios": scenarios,
        "summary": summarize(results, scenarios),
        "pages": [
            {
                "url": r.url,
                "path": r.path,
                "api_calls": [c.to_dict() for c in r.api_calls],
                "cells": [
                    {
                        "scenario": c.scenario,
                        "calls_broken": c.broken_calls,
                        "flags": [f.to_dict() for f in c.flags],
                    }
                    for c in r.cells
                ],
            }
            for r in results
        ],
    }


def has_flags(results: list) -> bool:
    return any(c.flags for r in results for c in r.cells)


def text_summary(results: list, scenarios: list) -> str:
    s = summarize(results, scenarios)
    lines = [
        "amagi-badday: %d page(s) x %d states = %d screenshots, %d flagged"
        % (s["pages"], s["states"], s["screenshots"], s["flagged_cells"]),
        "",
    ]
    for r in results:
        for c in r.cells:
            for f in c.flags:
                lines.append("FLAG  %-18s %-8s %-13s %s" % (r.path, c.scenario, f.kind, f.detail))
    if len(lines) == 2:
        lines.append("No flags.")
    for p in s["pages_without_api_calls"]:
        lines.append("Note  %s made no fetch/xhr calls, so only the baseline state was meaningful." % p)
    return "\n".join(lines)


_CSS = """
body{font:14px/1.4 system-ui,Segoe UI,sans-serif;margin:24px;background:#0f1115;color:#e6e6e6}
h1{margin:0 0 4px;font-size:22px} .sub{color:#9aa0a6;margin-bottom:16px}
.sum{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0 18px}
.stat{background:#1a1d24;border:1px solid #2a2f3a;border-radius:8px;padding:8px 14px}
.stat b{display:block;font-size:20px} .bad b{color:#ff6b6b} .ok b{color:#5ad17a}
table{border-collapse:separate;border-spacing:10px}
th{text-align:left;font-weight:600;color:#9aa0a6;padding:0 0 2px}
td{vertical-align:top;background:#1a1d24;border:1px solid #2a2f3a;border-radius:8px;padding:8px;width:260px}
td.flagged{border-color:#ff6b6b} td.rowname{background:none;border:none;width:150px;word-break:break-all}
img{width:244px;display:block;border-radius:4px;border:1px solid #333;cursor:zoom-in;background:#fff}
img.big{width:900px;max-width:90vw;cursor:zoom-out;position:relative;z-index:5}
.chip{display:inline-block;margin:6px 4px 0 0;padding:1px 8px;border-radius:10px;font-size:12px;background:#4a1d1d;color:#ffb3b3}
.pass{color:#5ad17a;font-size:12px;margin-top:6px} .meta{color:#9aa0a6;font-size:12px;margin-top:4px}
.detail{color:#c9ced6;font-size:12px;margin-top:2px;word-break:break-word}
label{color:#9aa0a6} details{margin:6px 0;color:#9aa0a6} code{color:#c9ced6}
"""

_JS = """
document.querySelectorAll('img').forEach(function(i){i.onclick=function(){i.classList.toggle('big')}});
var cb=document.getElementById('only');
cb.onchange=function(){document.querySelectorAll('tr.page').forEach(function(r){
  r.style.display=(cb.checked&&!r.querySelector('td.flagged'))?'none':''})};
"""


def _esc(x) -> str:
    return html.escape(str(x), quote=True)


def render_html(results: list, scenarios: list, base_url: str) -> str:
    s = summarize(results, scenarios)
    states = ["baseline"] + list(scenarios)
    out = ["<!doctype html><html lang='en'><head><meta charset='utf-8'>",
           "<meta name='viewport' content='width=device-width,initial-scale=1'>",
           "<title>amagi-badday contact sheet</title><style>%s</style></head><body>" % _CSS,
           "<h1>amagi-badday contact sheet</h1>",
           "<div class='sub'>%s &middot; amagi-badday %s &middot; click a screenshot to enlarge</div>"
           % (_esc(base_url), _esc(__version__))]
    flagged_cls = "bad" if s["flagged_cells"] else "ok"
    out.append("<div class='sum'>")
    out.append("<div class='stat'><b>%d</b>pages</div>" % s["pages"])
    out.append("<div class='stat'><b>%d</b>screenshots</div>" % s["screenshots"])
    out.append("<div class='stat %s'><b>%d</b>flagged</div>" % (flagged_cls, s["flagged_cells"]))
    for kind, n in sorted(s["flags_by_kind"].items()):
        out.append("<div class='stat bad'><b>%d</b>%s</div>" % (n, _esc(kind)))
    out.append("</div>")
    out.append("<label><input type='checkbox' id='only'> show only pages with flags</label>")
    out.append("<table><tr><th></th>%s</tr>" % "".join("<th>%s</th>" % _esc(x) for x in states))
    for r in results:
        out.append("<tr class='page'><td class='rowname'><b>%s</b>" % _esc(r.path))
        out.append("<div class='meta'>%d API call(s)</div>" % len(r.api_calls))
        if r.api_calls:
            items = "".join(
                "<div><code>%s %s</code> %s</div>" % (_esc(c.method), _esc(c.url), _esc(c.status)) for c in r.api_calls
            )
            out.append("<details><summary>calls</summary>%s</details>" % items)
        out.append("</td>")
        for c in r.cells:
            out.append("<td class='%s'>" % ("flagged" if c.flags else "clean"))
            if c.screenshot_b64:
                out.append("<img alt='%s %s' src='data:%s;base64,%s'>" % (_esc(r.path), _esc(c.scenario), c.mime, c.screenshot_b64))
            else:
                out.append("<div class='meta'>no screenshot</div>")
            for f in c.flags:
                out.append("<span class='chip'>%s</span><div class='detail'>%s</div>" % (_esc(f.kind), _esc(f.detail)))
            if not c.flags:
                out.append("<div class='pass'>no flags</div>")
            if c.scenario != "baseline":
                out.append("<div class='meta'>%d call(s) broken</div>" % c.broken_calls)
            out.append("</td>")
        out.append("</tr>")
    out.append("</table>")
    out.append("<div class='sub'>&mdash; Amagi Labs</div><script>%s</script></body></html>" % _JS)
    return "".join(out)


def write_html(path: str, results: list, scenarios: list, base_url: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(render_html(results, scenarios, base_url))


def write_json(path: str, results: list, scenarios: list, base_url: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(to_dict(results, scenarios, base_url), fh, indent=2)
        fh.write("\n")
