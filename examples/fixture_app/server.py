"""Tiny demo web app for amagi-badday (stdlib only, 127.0.0.1 only).

/fragile  spinner forever + uncaught error when the API gives no items or an error, and
          a name column that forces sideways scrolling with long names
/blank    wipes the whole page when the profile call fails or comes back empty
/robust   shows a loading state, an empty state, an error message and a sign-in prompt

Run:  python examples/fixture_app/server.py [--port 8742]
"""
import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ITEMS = {"items": [
    {"id": 1, "name": "Ada Lovelace", "plan": "Pro"},
    {"id": 2, "name": "Grace Hopper", "plan": "Team"},
    {"id": 3, "name": "Katherine Johnson", "plan": "Pro"},
]}
PROFILE = {"name": "Ada Lovelace", "email": "ada@example.com"}

STYLE = """<style>body{font:16px system-ui;margin:32px;max-width:720px}
h1{margin-top:0} .spinner{width:28px;height:28px;border:4px solid #ccc;border-top-color:#36c;
border-radius:50%;animation:spin 1s linear infinite} @keyframes spin{to{transform:rotate(360deg)}}
.row{padding:8px 0;border-bottom:1px solid #eee}.msg{padding:12px;background:#fff4e5;border-radius:6px}
nav a{margin-right:12px}</style>"""

NAV = "<nav><a href='/fragile'>Fragile</a><a href='/blank'>Blank</a><a href='/robust'>Robust</a></nav>"

INDEX = "<!doctype html><title>Demo app</title>%s<h1>Demo app</h1><p>Three pages with different habits.</p>%s" % (STYLE, NAV)

FRAGILE = """<!doctype html><title>Fragile</title>%s%s<h1>Customers</h1>
<div id="list"><div class="spinner" id="spin"></div><p>Loading customers</p></div>
<script>
fetch('/api/items').then(function(r){return r.json()}).then(function(data){
  var first = data.items[0].name;            // throws when the list is empty or the API errored
  document.getElementById('list').innerHTML = data.items.map(function(i){
    return '<div class="row"><span style="white-space:nowrap">' + i.name + '</span> - ' + i.plan + '</div>';
  }).join('');
});
</script>""" % (STYLE, NAV)

BLANK = """<!doctype html><title>Profile</title>%s%s<h1>Profile</h1><div id="p">Loading profile</div>
<script>
fetch('/api/profile').then(function(r){
  if (!r.ok) { document.body.innerHTML = ''; return; }
  return r.json();
}).then(function(p){
  if (!p) return;
  if (!p.name) { document.body.innerHTML = ''; return; }
  document.getElementById('p').textContent = p.name + ' (' + p.email + ')';
});
</script>""" % (STYLE, NAV)

ROBUST = """<!doctype html><title>Robust</title>%s%s<h1>Customers</h1>
<div id="list"><div class="spinner" id="spin"></div><p id="lt">Loading customers</p></div>
<script>
var box = document.getElementById('list');
function say(t){ box.innerHTML = '<div class="msg">' + t + '</div>'; }
fetch('/api/items').then(function(r){
  if (r.status === 401) { say('Your session expired. <a href="/robust">Sign in again</a>.'); return null; }
  if (!r.ok) { say('Could not load customers (error ' + r.status + '). Please try again.'); return null; }
  return r.json();
}).then(function(data){
  if (!data) return;
  var items = (data && data.items) || [];
  if (!items.length) { say('No customers yet. Add your first one to get started.'); return; }
  box.innerHTML = items.map(function(i){
    var d = document.createElement('div'); d.className = 'row';
    d.style.overflowWrap = 'anywhere'; d.textContent = i.name + ' - ' + i.plan;
    return d.outerHTML;
  }).join('');
}).catch(function(){ say('Something went wrong. Please try again.'); });
</script>""" % (STYLE, NAV)

PAGES = {"/": INDEX, "/fragile": FRAGILE, "/blank": BLANK, "/robust": ROBUST}
APIS = {"/api/items": ITEMS, "/api/profile": PROFILE}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, ctype, body):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in PAGES:
            return self._send(200, "text/html; charset=utf-8", PAGES[path])
        if path in APIS:
            return self._send(200, "application/json", json.dumps(APIS[path]))
        self._send(404, "text/plain", "not found")

    def log_message(self, *args):
        pass


def start(port=0):
    """Start the server in a background thread. Returns (server, base_url)."""
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, "http://127.0.0.1:%d" % server.server_address[1]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8742)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print("demo app on http://127.0.0.1:%d  (Ctrl+C to stop)" % a.port)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
