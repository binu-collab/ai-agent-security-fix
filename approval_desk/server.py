"""The Approval Desk web server.  Run:  python -m approval_desk.server

One page at http://127.0.0.1:8765, plus a small JSON API. It uses only
Python's standard library, and listens on this computer only.
"""

import json
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from assistant.crm import ACCOUNTS

from .desk import Desk

HOST, PORT = "127.0.0.1", 8765
PAGE = Path(__file__).with_name("index.html")
MAX_BODY = 100_000

desk = Desk()


def state():
    return {
        "customers": [{"id": a["id"], "company": a["company"]} for a in ACCOUNTS.values()],
        "queue": [asdict(p) for p in desk.queue],
        "decisions": [asdict(d) for d in reversed(desk.decisions)],
    }


def submit(body):
    message = str(body.get("message", ""))
    customer_id = body.get("customer_id") or None
    handled = desk.submit(message, customer_id)
    result = handled.result
    return {
        "replies": result.replies,
        "discounts": result.discounts,
        "meetings": result.meetings,
        "lookups": [record["company"] for record in result.lookups],
        "log": result.log,
        "held": [asdict(p) for p in handled.held],
    }


def decide(body):
    decision = desk.decide(int(body.get("id", 0)), bool(body.get("approve")))
    return asdict(decision) if decision else None


class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/api/state":
            self.send_json(state())
        elif self.path in ("/", "/index.html"):
            page = PAGE.read_bytes() if PAGE.exists() else b"Approval Desk"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        routes = {"/api/submit": submit, "/api/decide": decide}
        route = routes.get(self.path)
        # Only JSON is accepted. A web page on another site cannot send it
        # to this server without the browser asking first, so it cannot
        # press the buttons for you.
        if route is None or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            self.send_json({"error": "not allowed"}, 400)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > MAX_BODY:
                raise ValueError("too big")
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("not an object")
            data = route(body)
        except (ValueError, TypeError):
            self.send_json({"error": "bad request"}, 400)
            return
        if data is None:
            self.send_json({"error": "nothing is waiting with that id"}, 404)
            return
        self.send_json(data)

    def log_message(self, *args):
        pass  # keep the terminal quiet


def main():
    print(f"Approval Desk is open at http://{HOST}:{PORT}  (press Ctrl+C to stop)")
    HTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
