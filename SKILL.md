---
name: amagi-badday
description: Run the amagi-badday CLI against a running local web app to see how its pages look when the API breaks. It records each page's fetch/xhr calls, replays the page with empty, 500, slow, 401 and 300-character responses, screenshots every state into one HTML contact sheet, and flags blank pages, endless spinners and uncaught JS errors. Use after building or changing a frontend that loads data, when the user says an empty list or API error crashes a page, wants to check empty/error/loading states, or before shipping an AI-generated React or Next.js UI.
---

# amagi-badday

## When to use

- You or the user just built or changed a page that loads data from an API and nobody has seen its empty, error, slow or logged-out states.
- The user reports a white screen, a spinner that never ends, or a crash when a list is empty.
- Before handing over a vibe-coded frontend: run it, fix what is flagged, run again until it exits 0.

## How to run

The app must already be running. Use the dev server's URL.

```bash
amagi-badday http://localhost:3000 --path /dashboard --path /settings
amagi-badday http://localhost:3000 --crawl --max-pages 15
```

First time only: `amagi-badday --install-browser` (downloads Chromium for Playwright).

Useful flags: `--scenarios empty,500,slow,401,long`, `--slow-delay 10`, `--settle 1.5` (raise for slow-rendering apps), `-o report.html`, `--json report.json`.

Exit codes: `0` no flags, `1` flags found, `2` usage or runtime error.

## Reading the result

- The terminal lists one `FLAG` line per problem: path, scenario, flag kind, detail.
- Flag kinds: `blank`, `spinner`, `pageerror`, `console-error`, `overflow`, `load-error` (the page could not be loaded or read; it is the only flag for that state).
- Open the HTML contact sheet (default `badday-report.html`) to see the screenshots. Report what you saw, not just the flags. A page with no flag can still show a poor state, such as an empty table with no message.
- `--json` gives the same flags plus the recorded API calls per page, which is the quickest way to find which endpoint to guard.

## Fixing what it finds

- `pageerror` in `empty`: code indexes `data.items[0]` or reads a property of a missing object. Guard the access and add an empty state.
- `spinner` in `500` or `401`: the loading flag is only cleared on success. Clear it in `finally`, and show a message.
- `blank`: an error path unmounts the page or returns nothing. Render a message and a retry.
- `overflow` in `long`: add `overflow-wrap: anywhere` or truncate with an ellipsis.

Re-run after each fix until it exits 0.

## Limits to tell the user

- It only loads pages: no clicks, no forms. Only API calls made on load are broken.
- Broken responses are injected in the browser, but the baseline load and the `slow` scenario send real requests to the app, so use a dev or staging copy.
- Never point it at a site the user does not own.

— Amagi Labs
