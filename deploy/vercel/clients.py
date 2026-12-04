import json, os, sys
from http.server import BaseHTTPRequestHandler
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_lib")
sys.path.insert(0, LIB)
import server as S


def compute(edits):
    assert isinstance(edits, dict) and len(edits) <= 60
    for ch in edits.values():
        assert isinstance(ch, dict) and all(k in S.FIELDS and S.FIELDS[k](v) for k, v in ch.items())
    out = []
    for base in json.loads((S.APP / "data" / "clients.json").read_text(encoding="utf-8")):
        ch = edits.get(str(base["id"]))
        if ch:
            c = {**base, **ch}
            S.recommend(c, S.MODEL, S.CATALOG, base)
            c["missing"] = S.missing(c, S.MODEL, S.CATALOG, base)
            out.append(c)
        else:
            out.append(base)
    return out


class handler(BaseHTTPRequestHandler):
    def _send(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send(compute({}))

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            assert 0 < n <= 60_000
            out = compute(json.loads(self.rfile.read(n))["edits"])
        except Exception:
            return self._send({"error": "bad request"}, 400)
        self._send(out)
