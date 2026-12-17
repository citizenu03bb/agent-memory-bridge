"""Safety checks for third-party models and links (hermetic, simulated models)."""

import hashlib
import json
import multiprocessing
import os
import sys
import threading
import urllib.request
from pathlib import Path

import pytest

from agent_memory_bridge.graph import build, check, config, core, links

WEB = "claude:global/webapp_project"        # "Webapp deployed on staging with RTX 3060 GPU."
NPM = "claude:global/npm_global_prefix"
RULES = "claude:Projects-webapp/rules"
CODEX = "codex:rollout/webapp_agent_corrections"
SECRET_TEXT = "RTX 3060"


def write_cfg(text):
    p = config.config_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    config._CACHE["key"] = None


def recorder(tmp_path, name, answer="VERDICT: NONE\nREASON: unrelated"):
    """A fake CLI model: appends its stdin to <name>.log and prints `answer`."""
    script = tmp_path / f"{name}.py"
    log = tmp_path / f"{name}.log"
    script.write_text(
        "import sys\n"
        f"open({str(log)!r}, 'a').write(sys.stdin.read())\n"
        f"print({answer!r})\n")
    return script, log


def two_recorders(tmp_path, exclude="webapp_project"):
    cs, clog = recorder(tmp_path, "cloud")
    ls, llog = recorder(tmp_path, "local")
    write_cfg(f"""
providers:
  cloudp: {{type: cli, command: [{sys.executable}, {cs}]}}
  localp: {{type: cli, local: true, command: [{sys.executable}, {ls}]}}
models:
  cloudm: {{provider: cloudp}}
  localm: {{provider: localp}}
spark: [cloudm, localm]
reflect: [localm, cloudm]
cloud_exclude: '{exclude}'
""")
    return clog, llog


def gap(a, b, am=None, bm=None):
    return {"a": a, "b": b, "am": am or [a], "bm": bm or [b], "dist": 0.9,
            "inter": 0, "sizes": [3, 3], "score": 1.0}


@pytest.fixture
def server():
    """The graph server on a free port, serving pages built in the fake home."""
    from http.server import ThreadingHTTPServer
    from agent_memory_bridge.graph import server as srv
    os.makedirs(core.out_dir(), exist_ok=True)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield httpd.server_address[1]
    httpd.shutdown()


def post(port, path, body):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Origin": f"http://127.0.0.1:{port}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def fingerprint(paths):
    return {str(p): hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths}


# ── 1. cloud_exclude ─────────────────────────────────────────────────────────
def test_excluded_note_never_reaches_a_cloud_model_but_works_locally(tmp_path, server):
    clog, llog = two_recorders(tmp_path)
    g = core.Graph()

    # live reflection, direct and through the HTTP endpoint
    assert "never sent" in core.reflect_pair(g.nodes, WEB, NPM, "cloudm")["error"]
    assert "never sent" in post(server, "/api/reflect", {"a": WEB, "b": NPM, "model": "cloudm"})["error"]
    assert not clog.exists()
    assert post(server, "/api/reflect", {"a": WEB, "b": NPM, "model": "localm"})["none"] is True
    assert SECRET_TEXT in llog.read_text()

    # build-time spark: excluded anchor falls through to the local model
    spark = build._spark(g.nodes, gap(WEB, NPM), no_spark=False)
    assert spark["model"] == "localm"
    assert not clog.exists()

    # excluded note as a cluster member: the cloud model gets the others only
    spark = build._spark(g.nodes, gap(NPM, CODEX, am=[NPM, WEB], bm=[CODEX]), no_spark=False)
    assert spark["model"] == "cloudm"
    assert SECRET_TEXT not in clog.read_text() and "webapp project" not in clog.read_text()


# ── 2. spark fallbacks ───────────────────────────────────────────────────────
def test_all_spark_models_failing_still_builds(tmp_path, monkeypatch):
    write_cfg("""
providers: {nope: {type: cli, command: [false]}, gone: {type: cli, command: [no-such-binary-xyz]}}
models: {a: {provider: nope}, b: {provider: gone}}
spark: [a, b]
""")
    monkeypatch.setattr(core, "gaps", lambda *a, **k: [gap(WEB, NPM)])
    out = tmp_path / "g.html"
    st = build.build(out=str(out), quiet=True)
    assert out.exists()
    assert st["spark"].get("error") and not st["spark"].get("title")
    assert "not installed" in st["spark"]["error"]


# ── 3. cli provider sandbox ──────────────────────────────────────────────────
def test_cli_runs_in_empty_dir_with_minimal_env(monkeypatch):
    monkeypatch.setenv("OTHER_PROVIDER_KEY", "sk-other")
    monkeypatch.setenv("UNRELATED_SECRET", "s3cret")
    write_cfg(f"""
providers:
  api:   {{type: openai, base_url: https://api.example.com/v1, api_key_env: OTHER_PROVIDER_KEY}}
  probe: {{type: cli, command: [{sys.executable}, -c, "import os,json; print(json.dumps([os.getcwd(), os.listdir('.'), sorted(os.environ)]))"]}}
models: {{p: {{provider: probe}}, a: {{provider: api, model: x}}}}
""")
    out, _ = core.generate("p", "prompt")
    cwd, listing, env = json.loads(out)
    assert listing == [] and os.path.basename(cwd).startswith("memgraph-cli-")
    assert "OTHER_PROVIDER_KEY" not in env and "UNRELATED_SECRET" not in env
    assert set(env) <= {"HOME", "PATH", "LANG", "USER", "LOGNAME", "XDG_RUNTIME_DIR", "TERM", "LC_CTYPE"}


# ── 4. API keys ──────────────────────────────────────────────────────────────
API_CFG = """
providers: {api: {type: openai, base_url: https://api.example.com/v1, api_key_env: EXAMPLE_KEY}}
models: {big: {provider: api, model: big-1}}
spark: [big]
reflect: [big]
"""


def test_missing_key_is_a_clear_error():
    write_cfg(API_CFG)
    with pytest.raises(RuntimeError, match="EXAMPLE_KEY is not set"):
        core.generate("big", "p")
    assert "EXAMPLE_KEY is not set" in core.model_status("big")["note"]


def test_key_only_goes_in_the_auth_header(tmp_path, monkeypatch, capsys):
    key = "sk-THIS-MUST-NOT-LEAK-123"
    monkeypatch.setenv("EXAMPLE_KEY", key)
    write_cfg(API_CFG)
    seen = []

    class Resp:
        def __init__(self, body):
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return self.body

    def fake_urlopen(req, timeout=None):
        seen.append(req)
        answer = "VERDICT: BRIDGE\nTITLE: T\nIDEA: an idea\nWHY: w\nRATING: 3"
        return Resp(json.dumps({"choices": [{"message": {"content": answer}}]}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(core, "gaps", lambda *a, **k: [gap(NPM, RULES)])
    out = tmp_path / "g.html"
    st = build.build(out=str(out))                  # prints the stats (the "log")
    from agent_memory_bridge.cli import main
    main(["graph", "models"])
    printed = capsys.readouterr()
    assert st["spark"]["title"] == "T"
    assert seen and seen[0].get_header("Authorization") == "Bearer " + key
    assert key not in seen[0].data.decode()
    assert key not in out.read_text()
    assert key not in printed.out + printed.err


# ── 5. malformed, empty, slow answers ────────────────────────────────────────
@pytest.mark.parametrize("answer", ["blah blah, here are some thoughts",
                                    "VERDICT: BRIDGE\nWHY: no title or idea",
                                    "TITLE: only a title"])
def test_malformed_answers_are_not_bridges(tmp_path, answer):
    script, _ = recorder(tmp_path, "m", answer=answer)
    write_cfg(f"providers: {{p: {{type: cli, local: true, command: [{sys.executable}, {script}]}}}}\n"
              "models: {m: {provider: p}}\nreflect: [m]\n")
    g = core.Graph()
    res = core.reflect_pair(g.nodes, NPM, RULES, "m")
    assert res.get("none") is True and not res.get("title")


def test_empty_and_slow_answers_are_clean_errors():
    write_cfg(f"""
providers:
  empty: {{type: cli, local: true, command: [{sys.executable}, -c, "pass"]}}
  slow:  {{type: cli, local: true, command: [{sys.executable}, -c, "import time; time.sleep(5)"]}}
models: {{e: {{provider: empty}}, s: {{provider: slow}}}}
reflect: [e, s]
""")
    g = core.Graph()
    assert core.reflect_pair(g.nodes, NPM, RULES, "e") == {"error": "empty model response"}
    res = core.suggest_bridge(g.nodes, gap(NPM, RULES), model="s", timeout=1)
    assert "no answer after 1s" in res["error"]


# ── 6. no generic relay ──────────────────────────────────────────────────────
def test_reflect_endpoint_only_accepts_reflect_models(tmp_path, server):
    clog, _ = two_recorders(tmp_path, exclude="nothing-matches")
    write_cfg(open(config.config_path()).read().replace("reflect: [localm, cloudm]", "reflect: [localm]"))
    res = post(server, "/api/reflect", {"a": NPM, "b": RULES, "model": "cloudm"})
    assert "not in the reflect list" in res["error"]
    res = post(server, "/api/reflect", {"a": NPM, "b": RULES, "model": "ollama:anything"})
    assert "not in the reflect list" in res["error"]
    assert not clog.exists()


# ── 7. links are never automatic ─────────────────────────────────────────────
def test_spark_reflect_and_check_never_write_links(tmp_path, monkeypatch):
    script, _ = recorder(tmp_path, "b", answer="VERDICT: BRIDGE\nTITLE: T\nIDEA: link them\nWHY: w\nRATING: 5")
    write_cfg(f"providers: {{p: {{type: cli, local: true, command: [{sys.executable}, {script}]}}}}\n"
              "models: {m: {provider: p}}\nspark: [m]\nreflect: [m]\n")
    (Path(core.out_dir())).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(core, "gaps", lambda *a, **k: [gap(NPM, RULES)])
    st = build.build(out=str(tmp_path / "g.html"), quiet=True)
    assert st["spark"]["title"] == "T"
    g = core.Graph()
    assert core.reflect_pair(g.nodes, NPM, RULES, "m")["title"] == "T"
    check.check(NPM)
    from agent_memory_bridge.core import record_memory
    record_memory(title="Orphan", content="Webapp staging GPU.", agent="pi", evidence="user:asked in test")
    assert not links.links_path().exists()


# ── 8. linking never touches native notes ────────────────────────────────────
def test_link_does_not_modify_native_notes():
    files = [p for _, p in core.federated_catalog()]
    before = fingerprint(files)
    links.link(WEB, CODEX, reason="codex corrected the webapp", agent="pi")
    links.link(CODEX, RULES, reason="the corrections follow the rules", agent="pi")
    links.unlink(WEB, CODEX, reason="test", agent="pi")
    assert fingerprint(files) == before


# ── 9. edge cases ────────────────────────────────────────────────────────────
def test_link_edge_cases():
    with pytest.raises(ValueError, match="itself"):
        links.link("claude:webapp/rules", RULES, reason="same note by alias")
    # alias and full id are the same target: the second is a duplicate
    links.link(NPM, "claude:webapp/rules", reason="prefix used by the rules", agent="pi")
    with pytest.raises(ValueError, match="Already linked"):
        links.link(NPM, RULES, reason="again", agent="pi")
    # unlink then link again: linked, with the latest reason
    links.unlink(NPM, RULES, reason="wrong", agent="pi")
    links.link(NPM, RULES, reason="right after all", agent="pi")
    assert [(r["src"], r["dst"], r["reason"]) for r in links.list_links()] == [(NPM, RULES, "right after all")]


def test_link_in_both_note_and_log_counts_once():
    from agent_memory_bridge.config import get_claude_memory_dir
    (get_claude_memory_dir() / "deploy.md").write_text("Uses [[npm_global_prefix]].\n")
    links.link("claude:global/deploy", NPM, reason="deploy uses the prefix", agent="pi")
    g = core.Graph()
    assert sum(1 for e in g.edges if set(e) == {"claude:global/deploy", NPM}) == 1
    assert g.deg["claude:global/deploy"] == 1


# ── 10. concurrent writers ───────────────────────────────────────────────────
def _worker(args):
    src, dst, i = args
    try:
        links.link(src, dst, reason=f"writer {i}", agent=f"w{i}")
        return "ok"
    except ValueError:
        return "dup"


def test_concurrent_links_do_not_corrupt_the_log():
    pairs = [(NPM, RULES, i) for i in range(12)] + [(CODEX, WEB, i) for i in range(12, 24)] \
        + [(WEB, NPM, 24), (RULES, CODEX, 25)]
    ctx = multiprocessing.get_context("spawn")      # children inherit the isolated env
    with ctx.Pool(8) as pool:
        results = pool.map(_worker, pairs)
    assert results.count("ok") == 4                         # one per distinct pair
    lines = links.links_path().read_text().splitlines()
    assert len(lines) == 4 and all(json.loads(l)["op"] == "link" for l in lines)


def test_unreadable_lines_are_ignored():
    links.link(NPM, RULES, reason="good", agent="pi")
    with open(links.links_path(), "a") as f:
        f.write('{"op": "link", "src": "trunc\n')
        f.write("not json at all\n")
        f.write('["a list"]\n')
    links.link(WEB, NPM, reason="still works", agent="pi")
    assert {(r["src"], r["dst"]) for r in links.list_links()} == {(NPM, RULES), (WEB, NPM)}


# ── 11. rendering ────────────────────────────────────────────────────────────
def test_linked_note_renders_with_reason_and_leaves_orphans(tmp_path):
    from agent_memory_bridge.config import get_claude_memory_dir
    (get_claude_memory_dir() / "gpu_notes.md").write_text("Webapp staging GPU RTX 3060 notes.\n")
    nid = "claude:global/gpu_notes"
    assert nid in build.build(out=str(tmp_path / "a.html"), quiet=True)["orphans"]

    links.link(nid, WEB, reason="same staging GPU", agent="pi")
    out = tmp_path / "b.html"
    st = build.build(out=str(out), quiet=True)
    assert nid not in st["orphans"]
    import re
    data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>',
                                out.read_text(), re.S).group(1))
    edge = next(e for e in data["edges"] if {e["s"], e["t"]} == {nid, WEB})
    assert edge.get("via") == "links" and edge["reason"] == "same staging GPU" and not edge.get("sim")


# ── api_key_cmd: key fetched at call time, never stored or shown ─────────────
def _key_cfg(cmd):
    write_cfg(f"""
providers: {{api: {{type: openai, base_url: https://api.example.com/v1, api_key_cmd: {json.dumps(cmd)}}}}}
models: {{big: {{provider: api, model: big-1}}}}
spark: [big]
reflect: [big]
""")


def test_api_key_cmd_key_only_in_the_auth_header(tmp_path, monkeypatch, capsys):
    key = "sk-FROM-KEYRING-456"
    vault = tmp_path / "vault"                 # stands in for the keyring
    vault.write_text(key)
    _key_cfg([sys.executable, "-c", f"print(open({str(vault)!r}).read())"])
    seen = []

    class Resp:
        def __init__(self, body):
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return self.body

    def fake_urlopen(req, timeout=None):
        seen.append(req)
        answer = "VERDICT: NONE\nREASON: unrelated"
        return Resp(json.dumps({"choices": [{"message": {"content": answer}}]}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(core, "gaps", lambda *a, **k: [gap(NPM, RULES)])
    out = tmp_path / "g.html"
    st = build.build(out=str(out))
    from agent_memory_bridge.cli import main
    main(["graph", "models"])
    printed = capsys.readouterr()
    assert st["spark"]["none"] is True
    assert seen[0].get_header("Authorization") == "Bearer " + key
    assert key not in out.read_text() and key not in printed.out + printed.err
    assert key not in json.dumps(config.load())
    assert key not in os.environ.values()


def test_api_key_cmd_failures_are_clear_and_leak_nothing():
    _key_cfg([sys.executable, "-c", "import sys; print('sk-PARTIAL'); sys.exit(1)"])
    with pytest.raises(RuntimeError) as e:
        core.generate("big", "p")
    assert "returned no key (rc=1)" in str(e.value) and "PARTIAL" not in str(e.value)
    _key_cfg(["no-such-keyring-tool"])
    with pytest.raises(RuntimeError, match="is not installed"):
        core.generate("big", "p")
    assert "is not installed" in core.model_status("big")["note"]


def test_api_key_cmd_is_not_run_by_graph_models(tmp_path):
    marker = tmp_path / "ran"
    _key_cfg([sys.executable, "-c", f"open({str(marker)!r}, 'w'); print('k')"])
    assert core.model_status("big")["reachable"] is True
    assert not marker.exists()


def test_api_key_env_and_cmd_together_are_rejected():
    write_cfg("providers: {api: {type: openai, base_url: https://x/v1, api_key_env: K, api_key_cmd: [echo, k]}}")
    with pytest.raises(config.ConfigError, match="not both"):
        config.load()
