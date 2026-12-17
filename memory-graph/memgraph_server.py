#!/usr/bin/env python3
"""Local server for the memory graph + the shelf→quorum pipeline.

Drop-in replacement for `python -m http.server` in the /memory-graph skill:
it still serves ~/memory_graph.html over http (needed for the live Ollama
reflection — file:// can't fetch), and adds a few JSON endpoints that make the
"watch later" shelf a DURABLE, bidirectional artifact instead of browser-only
localStorage:

  POST /api/shelf     <- viz mirrors the shelf here on every save  (-> state/saved_sparks.json)
  GET  /api/shelf     -> the persisted shelf
  POST /api/queue     <- the "⚖ send to quorum" button enqueues a spark  (-> state/deepen_queue.json)
  GET  /api/queue     -> the deepen queue
  GET  /api/verdicts  -> the quorum verdicts the viz renders  (<- memgraph_deepen.py writes them)
  GET  /api/models    -> models for live reflection (installed Ollama models + cloud CLIs)
  POST /api/reflect   <- {a, b, model, deepen}: ask a model about two notes (ids only; the
                         prompt is built here from the memory files, never taken from the page)

Only memory_graph.html is served (not the rest of ~). /api/* answers only
same-origin requests (Host and Origin = this server), so another web page in
the browser cannot read the notes or spend cloud calls through it.

State lives in core.STATE_DIR (~/.local/state/agent-memory-bridge/memory-graph/). The in-session orchestrator (memgraph_deepen.py)
reads saved_sparks.json / deepen_queue.json and writes verdicts.json.

Bind is 127.0.0.1 only. Usage:  python3 memgraph_server.py [port=8731]
"""
import http.server
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memgraph_core as core  # noqa: E402

ROOT = os.path.expanduser("~")
STATE = core.STATE_DIR
os.makedirs(STATE, exist_ok=True)


def _path(name):
    return os.path.join(STATE, name)


def _load(name, default):
    try:
        with open(_path(name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save(name, data):
    tmp = _path(name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, _path(name))          # atomic


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _same_origin(self, post=False):
        """Host must be this server (no DNS rebinding); a POST must come from the
        graph page itself, as JSON (forces a CORS preflight that we never grant)."""
        port = self.server.server_address[1]
        ok_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host", "") not in ok_hosts:
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin not in {f"http://{h}" for h in ok_hosts}:
            return False
        if post and (origin is None
                     or not self.headers.get("Content-Type", "").startswith("application/json")):
            return False
        return True

    def do_GET(self):
        p = self.path.split("?", 1)[0]
        if p.startswith("/api/") and not self._same_origin():
            return self._json(403, {"error": "same-origin only"})
        if p == "/api/models":
            return self._json(200, core.list_models())
        if p == "/api/shelf":
            return self._json(200, _load("saved_sparks.json", []))
        if p == "/api/queue":
            return self._json(200, _load("deepen_queue.json", []))
        if p == "/api/verdicts":
            return self._json(200, _load("verdicts.json", {}))
        if p in ("/", "/memory_graph.html"):
            if p == "/":
                self.path = "/memory_graph.html"
            return super().do_GET()       # the one page, from ~
        return self._json(404, {"error": "not found"})

    def do_POST(self):
        p = self.path.split("?", 1)[0]
        if not self._same_origin(post=True):
            return self._json(403, {"error": "same-origin JSON only"})
        n = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(n) if n else b""
        try:
            data = json.loads(raw or b"null")
        except Exception:
            return self._json(400, {"error": "bad json"})

        if p == "/api/shelf":
            if not isinstance(data, list):
                return self._json(400, {"error": "expected a list"})
            _save("saved_sparks.json", data)
            return self._json(200, {"ok": True, "count": len(data)})

        if p == "/api/queue":
            if not (isinstance(data, dict) and data.get("sig")):
                return self._json(400, {"error": "expected {sig, ...}"})
            q = _load("deepen_queue.json", [])
            if data["sig"] not in [x.get("sig") for x in q]:
                q.append(data)
                _save("deepen_queue.json", q)
            return self._json(200, {"ok": True, "queued": len(q)})

        if p == "/api/reflect":
            if not isinstance(data, dict):
                return self._json(400, {"error": "expected {a, b, model, deepen}"})
            a, b, model = data.get("a"), data.get("b"), data.get("model")
            if not all(isinstance(x, str) and x for x in (a, b, model)):
                return self._json(400, {"error": "a, b and model are required"})
            build = _load("last_build.json", {})       # same notes and ids as the page
            nodes = core.Graph(build.get("memdir") or core.find_memory_dir(),
                               source=build.get("source")).nodes
            return self._json(200, core.reflect_pair(nodes, a, b, model, bool(data.get("deepen"))))

        return self._json(404, {"error": "unknown endpoint"})

    def log_message(self, *a):
        pass                              # quiet (no per-request stderr spam)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8731
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    sys.stderr.write("[memgraph-server] http://127.0.0.1:%d  (state: %s)\n" % (port, STATE))
    sys.stderr.flush()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
