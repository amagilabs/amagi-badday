# amagi-badday

Break your running web app's API responses one at a time, screenshot every page in each broken state, and get one HTML contact sheet with blank pages, endless spinners and uncaught errors flagged. For developers shipping React, Next.js and other JavaScript frontends who have only ever seen the happy path.

![demo](assets/demo.gif)

## Install

```bash
pipx install amagi-badday
amagi-badday --install-browser   # one time: downloads the Chromium build Playwright uses
```

Python 3.10 or newer. The only dependency is Playwright.

## Usage

Start your app, then point the tool at it. You do not write any tests.

```bash
amagi-badday http://localhost:3000                          # the start page
amagi-badday http://localhost:3000 --path /dashboard --path /settings
amagi-badday http://localhost:3000 --crawl --max-pages 15   # follow same-origin links
amagi-badday http://localhost:3000 --scenarios empty,500    # only some scenarios
amagi-badday http://localhost:3000 --json badday.json       # also write a JSON report
```

For each page it does this:

1. Loads the page normally and records its `fetch` and `xhr` calls (method, URL, status, content type, body). This is the baseline.
2. Loads the page again once per scenario, answering those same calls with a broken response:

| Scenario | What the page's API calls get |
|---|---|
| `empty` | Same shape with nothing in it: `[]`, or an object with its lists emptied (`{"items": []}`), or `{}`, or an empty body for non-JSON |
| `500` | HTTP 500 with a JSON error body |
| `slow` | The real response, delayed by 10 seconds (`--slow-delay`) |
| `401` | HTTP 401 with a JSON "session expired" body |
| `long` | Every string value in JSON padded or cut to 300 characters (URLs, dates, UUIDs and numbers are left alone) |

3. Screenshots each state and checks it:

| Flag | Meaning |
|---|---|
| `blank` | Almost no visible text and no images, inputs or buttons |
| `spinner` | A loading indicator is still visible after the wait: `aria-busy="true"`, `role="progressbar"`, class names such as `spinner`, `loading`, `skeleton`, or a "Loading..." text element |
| `pageerror` | An uncaught JavaScript error or unhandled promise rejection |
| `console-error` | A `console.error` call. The browser's own "Failed to load resource" lines are ignored, since every injected failure produces one |
| `overflow` | The page scrolls sideways in a state where the baseline did not (the usual result of long names) |
| `load-error` | The page could not be loaded or read (navigation failed or timed out). It is the only flag raised for that state, and the detail is the first line of the browser's error |

Errors and overflow that already happen in the baseline are not repeated in the scenario cells.

Real run against the demo app in this repo ([examples/README.md](examples/README.md)): `/fragile` spins forever and throws when the API returns nothing or an error, `/blank` wipes itself, and `/robust` shows a message in every state. The tool exits with `1` because it found flags.

```
$ amagi-badday http://127.0.0.1:8742 --path /fragile --path /blank --path /robust --slow-delay 3 --json badday-report.json
amagi-badday: 3 page(s) x 6 states = 18 screenshots, 7 flagged

FLAG  /fragile           empty    spinner       still visible after the wait: div#spin.spinner (class); p (text "Loading customers")
FLAG  /fragile           empty    pageerror     Cannot read properties of undefined (reading 'name')
FLAG  /fragile           500      spinner       still visible after the wait: div#spin.spinner (class); p (text "Loading customers")
FLAG  /fragile           500      pageerror     Cannot read properties of undefined (reading '0')
FLAG  /fragile           401      spinner       still visible after the wait: div#spin.spinner (class); p (text "Loading customers")
FLAG  /fragile           401      pageerror     Cannot read properties of undefined (reading '0')
FLAG  /fragile           long     overflow      page scrolls sideways (content 2241px wide in a 1280px window)
FLAG  /blank             empty    blank         page shows 0 characters of text and no images or controls
FLAG  /blank             500      blank         page shows 0 characters of text and no images or controls
FLAG  /blank             401      blank         page shows 0 characters of text and no images or controls

Contact sheet: badday-report.html
```

"7 flagged" counts screenshots with at least one flag; the list shows each flag. The contact sheet from that run (every screenshot is embedded, so the HTML file is a single file you can attach to a pull request or send to a teammate):

![contact sheet](assets/contact_sheet.png)

Exit codes: `0` no flags, `1` flags found, `2` usage or runtime error (bad arguments, Chromium missing, no page could be loaded). That makes it usable as a CI step.

## Options

```
amagi-badday URL [--path PATH]... [--crawl] [--max-pages N] [--scenarios LIST]
             [--slow-delay S] [--timeout S] [--settle S] [--viewport WxH]
             [-o FILE] [--json FILE] [--install-browser]
```

`--settle` is the extra wait after the network goes quiet before a page is judged (default 1.5 seconds). Raise it for apps that render slowly after data arrives.

## Scope and limits

- It only loads pages. It never clicks, types or submits forms. Only the API calls a page makes while loading are recorded and broken, so data that loads after a click is not covered.
- Responses are replaced inside the browser, so your server never sees the broken replies. The baseline load, and the real response used by `slow`, do reach your server as normal traffic. Run it against a dev or staging copy, not production, in case a page fires a write on load.
- Blank detection is based on the page's text and elements, not on pixels. A page that is blank because of CSS but still has hidden text can slip through.
- A page that shows an error banner but no spinner and no JavaScript error is reported as fine. Look at the screenshots; the contact sheet is there so you can see the states, not just the flags.
- Pages that make no `fetch`/`xhr` calls (server-rendered pages) are noted in the output, because only their baseline is meaningful.
- Chromium only. On Git Bash for Windows, set `MSYS_NO_PATHCONV=1` or use one `--path` per page, or the shell rewrites arguments that start with `/`.

## If this saved you time

A star helps other people find it.

## More from AmagiLabs

- [amagilabs](https://github.com/amagilabs): other small open source dev tools from the same lab.
- [amagi-hookguard](https://github.com/amagilabs/amagi-hookguard): Claude Code hooks that block destructive shell commands, force pushes and `.env` reads.
- [amagi-exposed](https://github.com/amagilabs/amagi-exposed): finds local LLM servers on your machine or LAN that answer without a password.
- [amagi-docleak](https://github.com/amagilabs/amagi-docleak): checks a file you are about to send for tracked changes, metadata and badly redacted text.

## License

MIT, see [LICENSE](LICENSE). Copyright (c) 2026 Amagisolutionsgroup, Inc. (AmagiLabs)

— Amagi Labs
