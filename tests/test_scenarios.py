import json

import pytest

from amagi_badday.scenarios import (
    LONG_LEN, SCENARIOS, build_mock, empty_json, long_json, pad_string, parse_scenarios,
)


def test_parse_scenarios_default_and_dedupe():
    assert parse_scenarios(",".join(SCENARIOS)) == list(SCENARIOS)
    assert parse_scenarios("empty, 500,empty") == ["empty", "500"]


def test_parse_scenarios_rejects_unknown():
    with pytest.raises(ValueError, match="unknown scenario"):
        parse_scenarios("empty,boom")
    with pytest.raises(ValueError):
        parse_scenarios(" , ")


def test_empty_list_and_object_shapes():
    assert empty_json([1, 2]) == []
    assert empty_json({"items": [1], "total": 1}) == {"items": [], "total": 1}
    assert empty_json({"name": "x", "nested": {"a": 1}}) == {}
    assert empty_json("text") is None


def test_build_mock_empty_json_keeps_content_type():
    m = build_mock("empty", "application/json; charset=utf-8", '{"items":[{"a":1}]}')
    assert m.status == 200
    assert json.loads(m.body) == {"items": []}
    assert m.content_type.startswith("application/json")


def test_build_mock_empty_non_json_is_empty_body():
    m = build_mock("empty", "text/html", "<p>hi</p>")
    assert m.status == 200 and m.body == ""


def test_build_mock_empty_sniffs_json_without_content_type():
    m = build_mock("empty", "", "[1,2,3]")
    assert m.body == "[]"


def test_build_mock_errors():
    assert build_mock("500", "application/json", "{}").status == 500
    m = build_mock("401", "text/plain", "x")
    assert m.status == 401 and "Unauthorized" in m.body


def test_slow_uses_real_response():
    assert build_mock("slow", "application/json", "{}") is None


def test_pad_string_exact_length_and_prefix():
    out = pad_string("Ada")
    assert len(out) == LONG_LEN and out.startswith("Ada ")
    assert len(pad_string("x" * 500)) == LONG_LEN


@pytest.mark.parametrize("keep", [
    "https://example.com/a.png", "/static/x.png", "2026-12-13T10:00:00Z",
    "123e4567-e89b-12d3-a456-426614174000", "42", "", "data:image/png;base64,AAA",
])
def test_pad_string_leaves_urls_dates_ids_alone(keep):
    assert pad_string(keep) == keep


def test_long_json_recurses_and_keeps_non_strings():
    data = {"name": "Bob", "n": 3, "ok": True, "tags": ["a", {"t": "b"}], "avatar": "https://x/y.png"}
    out = long_json(data)
    assert len(out["name"]) == LONG_LEN
    assert out["n"] == 3 and out["ok"] is True
    assert len(out["tags"][0]) == LONG_LEN and len(out["tags"][1]["t"]) == LONG_LEN
    assert out["avatar"] == "https://x/y.png"


def test_build_mock_long_non_json_unchanged():
    m = build_mock("long", "text/plain", "hello")
    assert m.body == "hello"
