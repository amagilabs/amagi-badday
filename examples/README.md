# Demo app

`fixture_app/server.py` is a tiny stdlib web app (no dependencies, listens on 127.0.0.1 only) with three pages that handle a broken API in different ways. It is what the demo GIF and the README output were recorded against, and what the end-to-end test runs.

| Page | Behavior |
|---|---|
| `/fragile` | Shows a spinner, then reads `data.items[0].name`. With an empty list, a 500 or a 401 it throws and the spinner never goes away. A `nowrap` name column makes the page scroll sideways with long names. |
| `/blank` | Replaces the whole page with nothing when the profile call fails or returns no name. |
| `/robust` | Shows a loading state, then a message for empty, error and expired-session responses, and wraps long names. |

Run it yourself:

```bash
python examples/fixture_app/server.py            # http://127.0.0.1:8742
amagi-badday http://127.0.0.1:8742 --path /fragile --path /blank --path /robust --slow-delay 3
```

`fixture_run.txt` is the real terminal output of that run (progress lines go to stderr and are not included). Error message wording can differ slightly between Chromium versions.
