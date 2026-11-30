"""Tiny demo server (stdlib only).

    python3 server.py            -> http://localhost:8000

GET  /                      dashboard (client table)
GET  /customer.html?id=123  client widget, embeddable as iframe
GET  /api/feedback          latest entry per client and product
POST /api/feedback          {"client_id": 123, "lob": "Life", "action": ACTIONS, "note"?: text,
                             "when" + "kind": only for reminders}
Decisions are appended to data/feedback.jsonl: that log is the training signal
for the next model version (recommended -> sold yes/no).
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app"
LOG = ROOT / "data" / "feedback.jsonl"
ACTIONS = ("accept", "reject", "won", "lost", "reminder", "note", "reset")
KINDS = ("callback", "contract_end")  # why the reminder was set


def current_state() -> dict:
    state = {}
    if LOG.exists():
        for line in LOG.read_text().splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            key = f"{e['client_id']}:{e['lob']}"
            if e["action"] == "reset":
                state.pop(key, None)
            else:
                if e["action"] == "appointment":  # older log entries
                    e = {**e, "action": "reminder", "kind": "callback"}
                old = state.get(key, {})
                if e["action"] == "note":  # changes the note, keeps the result
                    e = {**old, "note": e.get("note", ""), "ts": e["ts"]}
                state[key] = {"note": old.get("note", ""),
                              **{k: e[k] for k in ("action", "when", "kind", "note", "ts") if k in e}}
    return state


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(APP), **kw)

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path.startswith("/api/feedback"):
            return self._json(current_state())
        return super().do_GET()

    def do_POST(self):
        if not self.path.startswith("/api/feedback"):
            return self._json({"error": "not found"}, 404)
        n = int(self.headers.get("Content-Length", 0))
        try:
            e = json.loads(self.rfile.read(n))
            assert e["action"] in ACTIONS
            out = {"client_id": int(e["client_id"]), "lob": str(e["lob"]), "action": e["action"], "ts": time.time()}
            if e["action"] == "reminder":
                assert e["kind"] in KINDS
                out["kind"] = e["kind"]
                out["when"] = dt.datetime.strptime(e["when"], "%Y-%m-%dT%H:%M").strftime("%Y-%m-%dT%H:%M")
            if "note" in e:
                assert isinstance(e["note"], str) and len(e["note"]) <= 500
                out["note"] = e["note"].strip()
            e = out
        except Exception:
            return self._json({"error": "bad request"}, 400)
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a") as f:
            f.write(json.dumps(e) + "\n")
        return self._json(current_state())

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"Demo running on http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
