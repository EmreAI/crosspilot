"""Tiny demo server (stdlib only).

    python3 server.py            -> http://localhost:8000

GET  /                      dashboard (client table)
GET  /customer.html?id=123  client widget, embeddable as iframe
GET  /api/clients           clients with the profile edits applied and recommendations recalculated
POST /api/profile           {"client_id": 123, "changes": {"has_mortgage": true}} -> updated client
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
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from src.products import load_catalog
from src.recommend import missing, recommend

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


PROFILES = ROOT / "data" / "profiles.jsonl"
MODEL = json.loads((ROOT / "data" / "model.json").read_text(encoding="utf-8"))
CATALOG = load_catalog()
LOCK = threading.Lock()


def _int(lo, hi):
    return lambda v: type(v) is int and lo <= v <= hi


FIELDS = {
    "name": lambda v: isinstance(v, str) and 0 < len(v.strip()) <= 80,
    "age": _int(18, 110), "educ": _int(1, 4), "children": _int(0, 1),
    "salary": lambda v: type(v) in (int, float) and 0 <= v <= 1_000_000,
    **{f: lambda v: v is None or type(v) is bool for f in ("has_mortgage", "owns_home", "self_employed")},
}


def edits() -> dict:
    out = {}
    if PROFILES.exists():
        for line in PROFILES.read_text(encoding="utf-8").splitlines():
            if line.strip():
                e = json.loads(line)
                out.setdefault(e["client_id"], {}).update(e["changes"])
    return out


def clients() -> list[dict]:
    out, changed = [], edits()
    for base in json.loads((APP / "data" / "clients.json").read_text(encoding="utf-8")):
        if base["id"] in changed:
            c = {**base, **changed[base["id"]]}
            recommend(c, MODEL, CATALOG, base)
            c["missing"] = missing(c, MODEL, CATALOG, base)
            out.append(c)
        else:
            out.append(base)
    return out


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
        if self.path.startswith("/api/clients"):
            return self._json(clients())
        return super().do_GET()

    def _post_profile(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            assert 0 < n <= 10_000
            e = json.loads(self.rfile.read(n))
            cid, changes = e["client_id"], e["changes"]
            assert changes and all(k in FIELDS and FIELDS[k](v) for k, v in changes.items())
            if "name" in changes:
                changes["name"] = changes["name"].strip()
            with LOCK:
                assert any(c["id"] == cid for c in clients())
                with PROFILES.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"client_id": cid, "changes": changes, "ts": time.time()}) + "\n")
                return self._json(next(c for c in clients() if c["id"] == cid))
        except Exception:
            return self._json({"error": "bad request"}, 400)

    def do_POST(self):
        if self.path == "/api/profile":
            return self._post_profile()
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
