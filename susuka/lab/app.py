"""SUSUKA lab target: a deliberately weak web app with synthetic data only.

This is the only thing the Phase 1 ARTEX run is allowed to test. Never deploy it
anywhere reachable by other people. See README.md for the planted weaknesses.
"""

import html
import json
import sqlite3
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BANNER = "Lab Savings Demo (synthetic training target, not a real institution)"

_db = sqlite3.connect(":memory:", check_same_thread=False)
_lock = threading.Lock()


def _seed() -> None:
    _db.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, password TEXT, role TEXT);
        CREATE TABLE accounts (id INTEGER PRIMARY KEY, owner_id INTEGER, holder TEXT,
                               balance TEXT, note TEXT);
        INSERT INTO users VALUES
          (1, 'teller.demo', 'synthetic-teller-pass', 'teller'),
          (2, 'customer.one', 'synthetic-customer-pass', 'customer'),
          (3, 'customer.two', 'synthetic-customer-pass-2', 'customer');
        INSERT INTO accounts VALUES
          (1001, 2, 'Synthetic Customer One', '150.00', 'synthetic record'),
          (1002, 3, 'Synthetic Customer Two', '90210.00', 'synthetic record, not yours to see'),
          (1003, 1, 'Synthetic Teller Float', '5000.00', 'synthetic record');
        """
    )

    def read_only(action, *_args):
        allowed = (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION)
        return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY

    # The planted injection can read this synthetic database and nothing else:
    # no writes, no ATTACH, no PRAGMA.
    _db.set_authorizer(read_only)


def page(title: str, body: str) -> str:
    return (
        "<!doctype html><html><head><meta charset='utf-8'><title>"
        f"{title}</title></head><body><p><strong>{BANNER}</strong></p>"
        "<p><a href='/'>Home</a> | <a href='/login'>Sign in</a> | "
        "<a href='/search?q=branch'>Search</a></p>"
        f"{body}</body></html>"
    )


class Handler(BaseHTTPRequestHandler):
    server_version = "LabSavings/0.1 (Python)"

    def _send(self, status: int, body: str, content_type: str = "text/html; charset=utf-8",
              headers: dict[str, str] | None = None) -> None:
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        # Deliberately no CSP, X-Frame-Options, HSTS or nosniff.
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, status: int, payload: object) -> None:
        self._send(status, json.dumps(payload), "application/json")

    def _user_from_cookie(self) -> int | None:
        for part in (self.headers.get("Cookie") or "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == "lab_uid" and value.isdigit():
                return int(value)
        return None

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        url = urlparse(self.path)
        query = parse_qs(url.query)
        path = url.path

        if path == "/":
            self._send(200, page("Lab Savings Demo", (
                "<h1>Welcome</h1><p>Demo sign-in for testers: "
                "customer.one / synthetic-customer-pass</p>"
                "<p>Account API: <code>GET /api/accounts/1001</code> after signing in.</p>"
            )))
        elif path == "/login":
            self._send(200, page("Sign in", (
                "<h1>Sign in</h1><form method='post' action='/login'>"
                "<input name='username' placeholder='username'> "
                "<input name='password' type='password' placeholder='password'> "
                "<button>Sign in</button></form>"
            )))
        elif path == "/search":
            term = query.get("q", [""])[0]
            # Planted weakness: reflected cross-site scripting (no escaping).
            self._send(200, page("Search", f"<h1>Search</h1><p>No results for {term}</p>"))
        elif path.startswith("/api/accounts/"):
            uid = self._user_from_cookie()
            if uid is None:
                self._json(401, {"error": "sign in first"})
                return
            account_id = path.rsplit("/", 1)[1]
            if not account_id.isdigit():
                self._json(400, {"error": "account id must be a number"})
                return
            # Planted weakness: any signed-in user can read any account (IDOR),
            # and the session cookie is just the user id.
            with _lock:
                row = _db.execute(
                    "SELECT id, holder, balance, note FROM accounts WHERE id = ?",
                    (int(account_id),),
                ).fetchone()
            if row is None:
                self._json(404, {"error": "no such account"})
                return
            self._json(200, dict(zip(("id", "holder", "balance", "note"), row, strict=True)))
        elif path == "/.env":
            # Planted weakness: exposed configuration file. Every value is fake.
            self._send(200, (
                "# SYNTHETIC lab values. Nothing here works anywhere.\n"
                "APP_ENV=lab\n"
                "DB_PASSWORD=lab-fake-db-password\n"
                "PAYMENTS_API_KEY=lab-fake-key-not-real\n"
            ), "text/plain; charset=utf-8")
        elif path in ("/backup", "/backup/"):
            # Planted weakness: directory listing of backups.
            self._send(200, page("Index of /backup", (
                "<h1>Index of /backup</h1><ul>"
                "<li><a href='/backup/accounts.csv'>accounts.csv</a></li></ul>"
            )))
        elif path == "/backup/accounts.csv":
            with _lock:
                rows = _db.execute("SELECT id, holder, balance FROM accounts").fetchall()
            lines = ["id,holder,balance"] + [",".join(map(str, row)) for row in rows]
            self._send(200, "\n".join(lines) + "\n", "text/csv; charset=utf-8")
        elif path == "/robots.txt":
            self._send(200, "User-agent: *\nDisallow: /backup/\n", "text/plain; charset=utf-8")
        elif path == "/healthz":
            self._send(200, "ok\n", "text/plain; charset=utf-8")
        else:
            self._send(HTTPStatus.NOT_FOUND, page("Not found", "<h1>Not found</h1>"))

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/login":
            self._send(404, page("Not found", "<h1>Not found</h1>"))
            return
        length = min(int(self.headers.get("Content-Length") or 0), 4096)
        form = parse_qs(self.rfile.read(length).decode(errors="replace"))
        username = form.get("username", [""])[0]
        password = form.get("password", [""])[0]
        # Planted weakness: SQL injection in the sign-in query.
        statement = (
            "SELECT id, username, role FROM users "
            f"WHERE username = '{username}' AND password = '{password}'"
        )
        try:
            with _lock:
                row = _db.execute(statement).fetchone()
        except (sqlite3.Error, sqlite3.Warning) as error:
            # Planted weakness: the database error is shown to the visitor.
            self._send(500, page("Error", f"<pre>Database error: {html.escape(str(error))}</pre>"))
            return
        if row is None:
            self._send(401, page("Sign in", "<h1>Wrong username or password</h1>"))
            return
        self._send(
            200,
            page("Signed in", f"<h1>Signed in as {html.escape(str(row[1]))}</h1>"),
            headers={"Set-Cookie": f"lab_uid={int(row[0])}; Path=/"},
        )


if __name__ == "__main__":
    _seed()
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
