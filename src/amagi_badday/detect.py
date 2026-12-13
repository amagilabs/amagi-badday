"""Detection heuristics. `classify` works on plain data so it is testable without a browser."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

MIN_TEXT = 10  # visible characters below which a page with no media/controls counts as blank

# JS run inside the page. Returns plain data for classify().
FACTS_JS = r"""
() => {
  const vis = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    const s = getComputedStyle(el);
    return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity) > 0;
  };
  const describe = (el) => {
    const id = el.id ? '#' + el.id : '';
    const cls = (el.getAttribute('class') || '').trim().split(/\s+/).filter(Boolean).slice(0, 2).join('.');
    return el.tagName.toLowerCase() + id + (cls ? '.' + cls : '');
  };
  const classRe = /(^|[\s_-])(spinner|spin|loader|loading|skeleton|shimmer|circularprogress)([\s_-]|$)/i;
  const textRe = /^\s*(loading|please wait|fetching)\b[^.\n]{0,30}$/i;
  const spinners = [];
  const all = document.body ? document.body.querySelectorAll('*') : [];
  for (const el of all) {
    if (spinners.length >= 5) break;
    if (['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(el.tagName)) continue;
    let why = null;
    if (el.getAttribute('aria-busy') === 'true') why = 'aria-busy';
    else if ((el.getAttribute('role') || '') === 'progressbar') why = 'role=progressbar';
    else if (classRe.test(el.getAttribute('class') || '')) why = 'class';
    else if (el.children.length === 0 && textRe.test(el.textContent || '')) why = 'text "' + el.textContent.trim().slice(0, 30) + '"';
    if (why && vis(el)) spinners.push(describe(el) + ' (' + why + ')');
  }
  const text = document.body ? (document.body.innerText || '').trim() : '';
  let media = 0;
  for (const el of document.querySelectorAll('img,canvas,video,iframe,input,textarea,select,button')) {
    if (vis(el)) media++;
  }
  const de = document.documentElement;
  return {
    textLen: text.length,
    textSample: text.slice(0, 80),
    media: media,
    spinners: spinners,
    scrollW: de.scrollWidth,
    clientW: de.clientWidth,
  };
}
"""


@dataclass
class Flag:
    kind: str  # blank | spinner | pageerror | console-error | overflow | load-error
    detail: str = ""

    def to_dict(self) -> dict:
        return {"kind": self.kind, "detail": self.detail}


@dataclass
class Facts:
    text_len: int = 0
    text_sample: str = ""
    media: int = 0
    spinners: list = field(default_factory=list)
    scroll_w: int = 0
    client_w: int = 0
    page_errors: list = field(default_factory=list)
    console_errors: list = field(default_factory=list)
    load_error: Optional[str] = None

    @classmethod
    def from_js(cls, raw: dict, page_errors=(), console_errors=()) -> "Facts":
        return cls(
            text_len=int(raw.get("textLen", 0)),
            text_sample=str(raw.get("textSample", "")),
            media=int(raw.get("media", 0)),
            spinners=list(raw.get("spinners", [])),
            scroll_w=int(raw.get("scrollW", 0)),
            client_w=int(raw.get("clientW", 0)),
            page_errors=list(page_errors),
            console_errors=list(console_errors),
        )


_RESOURCE_NOISE = re.compile(r"^Failed to load resource")


def is_console_noise(text: str) -> bool:
    """Browser-generated "Failed to load resource: ... 500" lines appear for every injected failure."""
    return bool(_RESOURCE_NOISE.match(text))


def classify(facts: Facts, baseline: Optional[Facts] = None, min_text: int = MIN_TEXT) -> list:
    """Turn page facts into flags. Errors/overflow already present in the baseline are not repeated."""
    flags: list = []
    if facts.load_error:
        return [Flag("load-error", facts.load_error)]
    if facts.text_len < min_text and facts.media == 0 and not facts.spinners:
        flags.append(Flag("blank", "page shows %d characters of text and no images or controls" % facts.text_len))
    if facts.spinners:
        flags.append(Flag("spinner", "still visible after the wait: " + "; ".join(facts.spinners[:3])))
    base_pe = set(baseline.page_errors) if baseline else set()
    for msg in dict.fromkeys(facts.page_errors):
        if msg not in base_pe:
            flags.append(Flag("pageerror", msg[:200]))
    base_ce = set(baseline.console_errors) if baseline else set()
    for msg in dict.fromkeys(facts.console_errors):
        if msg not in base_ce:
            flags.append(Flag("console-error", msg[:200]))
    if facts.scroll_w > facts.client_w + 1:
        base_over = bool(baseline and baseline.scroll_w > baseline.client_w + 1)
        if not base_over:
            flags.append(
                Flag("overflow", "page scrolls sideways (content %dpx wide in a %dpx window)" % (facts.scroll_w, facts.client_w))
            )
    return flags
