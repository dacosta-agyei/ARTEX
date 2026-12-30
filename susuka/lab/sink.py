"""Development webhook sink: prints what ARTEX's webhook channel sends.

It exists so the payload shape can be seen and turned into test fixtures before
SUSUKA's receiver is wired up. Header values are not printed, only their names.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        length = min(int(self.headers.get("Content-Length") or 0), 1_000_000)
        raw = self.rfile.read(length).decode(errors="replace")
        try:
            body: object = json.loads(raw)
        except json.JSONDecodeError:
            body = raw
        print(json.dumps({
            "path": self.path,
            "header_names": sorted(self.headers.keys()),
            "body": body,
        }), flush=True)
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
