from amagi_badday.detect import Facts, classify, is_console_noise


def facts(**kw):
    base = dict(text_len=500, media=3, scroll_w=1280, client_w=1280)
    base.update(kw)
    return Facts(**base)


def kinds(flags):
    return [f.kind for f in flags]


def test_healthy_page_has_no_flags():
    assert classify(facts()) == []


def test_blank_page_flagged():
    assert kinds(classify(facts(text_len=2, media=0))) == ["blank"]


def test_page_with_only_a_button_is_not_blank():
    assert classify(facts(text_len=0, media=1)) == []


def test_spinner_flagged_with_detail():
    flags = classify(facts(spinners=["div.spinner (class)"]))
    assert kinds(flags) == ["spinner"]
    assert "div.spinner" in flags[0].detail


def test_spinner_only_page_is_spinner_not_blank():
    assert kinds(classify(facts(text_len=0, media=0, spinners=["div (aria-busy)"]))) == ["spinner"]


def test_page_and_console_errors_flagged_and_deduped():
    f = facts(page_errors=["boom", "boom"], console_errors=["bad"])
    assert kinds(classify(f)) == ["pageerror", "console-error"]


def test_errors_already_in_baseline_not_repeated():
    base = facts(page_errors=["boom"], console_errors=["bad"])
    f = facts(page_errors=["boom", "new"], console_errors=["bad"])
    flags = classify(f, base)
    assert [(x.kind, x.detail) for x in flags] == [("pageerror", "new")]


def test_overflow_flagged_unless_baseline_had_it():
    wide = facts(scroll_w=2000)
    assert kinds(classify(wide)) == ["overflow"]
    assert classify(wide, facts(scroll_w=2000)) == []
    assert classify(facts(scroll_w=1281)) == []  # 1px tolerance


def test_load_error_short_circuits():
    f = facts(text_len=0, media=0)
    f.load_error = "net::ERR_CONNECTION_REFUSED"
    assert kinds(classify(f)) == ["load-error"]


def test_from_js_maps_fields():
    f = Facts.from_js({"textLen": 4, "media": 1, "spinners": ["x"], "scrollW": 9, "clientW": 8}, ["e"], ["c"])
    assert (f.text_len, f.media, f.spinners, f.scroll_w, f.client_w) == (4, 1, ["x"], 9, 8)
    assert f.page_errors == ["e"] and f.console_errors == ["c"]


def test_console_noise_filter():
    assert is_console_noise("Failed to load resource: the server responded with a status of 500 (Internal Server Error)")
    assert not is_console_noise("Uncaught TypeError: x is undefined")
