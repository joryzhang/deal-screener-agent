"""Single-page demo UI, stdlib only:  python3 app.py  ->  http://127.0.0.1:8765"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from screener import Deal, Profile, screen_all, verdicts_to_markdown

PAGE = """<!doctype html><meta charset=utf-8><title>Deal Screener</title>
<body style="font-family:system-ui;max-width:720px;margin:40px auto;padding:0 16px">
<h1>Deal Screener Agent</h1>
<p>Paste deals JSON (or load the samples) and screen them against your real constraints: region, student status, card, deadlines.</p>
<textarea id=in rows=14 style="width:100%"></textarea><br>
<button onclick="load()">Load samples</button>
<button onclick="run()">Screen deals</button>
<pre id=out style="white-space:pre-wrap"></pre>
<script>
async function load(){document.getElementById('in').value=
  JSON.stringify(await (await fetch('/samples')).json(),null,2)}
async function run(){const r=await fetch('/screen',{method:'POST',
  body:document.getElementById('in').value});
  document.getElementById('out').textContent=await r.text()}
</script></body>"""


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/samples":
            body = open("samples.json", "rb").read()
            self.send_response(200); self.send_header("Content-Type", "application/json")
        else:
            body = PAGE.encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        profile = Profile(**payload["profile"])
        deals = [Deal(**d) for d in payload["deals"]]
        body = verdicts_to_markdown(screen_all(deals, profile)).encode()
        self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("http://127.0.0.1:8765")
    HTTPServer(("127.0.0.1", 8765), H).serve_forever()
