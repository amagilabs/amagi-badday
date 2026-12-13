"""Scenario definitions and response-body mutation (pure logic, no browser)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Optional

SCENARIOS = ("empty", "500", "slow", "401", "long")
LONG_LEN = 300

_SKIP_STRING = re.compile(
    r"^(https?://|/|data:|mailto:|#)"  # urls and paths
    r"|^\d{4}-\d{2}-\d{2}"  # iso dates
    r"|^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"  # uuids
    r"|^[\d.,:\s+-]+$"  # numbers/times kept as strings
)
_PAD_WORDS = "Wolfeschlegelsteinhausenbergerdorff lorem ipsum dolor sit amet consectetur"


def parse_scenarios(text: str) -> list[str]:
    """Parse a comma list such as "empty,500". Raises ValueError on unknown names."""
    names = [n.strip() for n in text.split(",") if n.strip()]
    if not names:
        raise ValueError("no scenarios given")
    bad = [n for n in names if n not in SCENARIOS]
    if bad:
        raise ValueError(
            "unknown scenario(s): %s (choose from %s)" % (", ".join(bad), ", ".join(SCENARIOS))
        )
    seen: list[str] = []
    for n in names:
        if n not in seen:
            seen.append(n)
    return seen


def empty_json(value: Any) -> Any:
    """The "nothing here yet" version of a JSON value.

    list -> []; object with list values -> same keys with those lists emptied
    (the usual empty-state shape, e.g. {"items": []}); object without any list
    -> {}; scalar/null -> null.
    """
    if isinstance(value, list):
        return []
    if isinstance(value, dict):
        if any(isinstance(v, list) for v in value.values()):
            return {k: ([] if isinstance(v, list) else v) for k, v in value.items()}
        return {}
    return None


def pad_string(s: str, length: int = LONG_LEN) -> str:
    """Pad/replace a string so it is exactly `length` characters (words, one unbroken run)."""
    if not s or _SKIP_STRING.search(s):
        return s
    if len(s) >= length:
        return s[:length]
    filler = (" " + _PAD_WORDS) * (length // len(_PAD_WORDS) + 2)
    return (s + filler)[:length]


def long_json(value: Any, length: int = LONG_LEN) -> Any:
    if isinstance(value, str):
        return pad_string(value, length)
    if isinstance(value, list):
        return [long_json(v, length) for v in value]
    if isinstance(value, dict):
        return {k: long_json(v, length) for k, v in value.items()}
    return value


@dataclass
class Mock:
    status: int
    content_type: str
    body: str


def _is_json_type(content_type: str) -> bool:
    ct = (content_type or "").lower()
    return "json" in ct


def build_mock(scenario: str, content_type: str, body: Optional[str]) -> Optional[Mock]:
    """The fake response for `scenario`, or None when the real response is used (slow)."""
    content_type = content_type or ""
    if scenario == "500":
        return Mock(500, "application/json", json.dumps({"error": "Internal Server Error"}))
    if scenario == "401":
        return Mock(401, "application/json", json.dumps({"error": "Unauthorized", "message": "Session expired"}))
    if scenario == "slow":
        return None
    parsed: Any = None
    is_json = False
    if body is not None and (_is_json_type(content_type) or body.lstrip()[:1] in ("{", "[")):
        try:
            parsed = json.loads(body)
            is_json = True
        except ValueError:
            is_json = False
    if scenario == "empty":
        if is_json:
            return Mock(200, content_type or "application/json", json.dumps(empty_json(parsed)))
        return Mock(200, content_type or "text/plain", "")
    if scenario == "long":
        if is_json:
            return Mock(200, content_type or "application/json", json.dumps(long_json(parsed)))
        return Mock(200, content_type or "text/plain", body or "")
    raise ValueError("unknown scenario: %s" % scenario)
