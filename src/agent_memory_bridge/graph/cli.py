"""`agent-memory-bridge graph …` subcommands."""
import json
import os
import subprocess
import sys
import time
import urllib.request

DEFAULT_PORT = 8731


def add_parser(subparsers):
    gp = subparsers.add_parser("graph", help="Memory graph: build, serve, analyse and check the federated store.")
    gs = gp.add_subparsers(dest="graph_cmd", required=True)

    b = gs.add_parser("build", help="Write the interactive HTML constellation and print its stats.")
    b.add_argument("--no-spark", action="store_true", help="Skip the model-proposed bridge.")
    b.add_argument("--open", action="store_true", help="Open the page in a browser afterwards (file://).")
    b.add_argument("--out", help="Output HTML path (default: $XDG_DATA_HOME/agent-memory-bridge/memory_graph.html).")

    s = gs.add_parser("serve", help="Serve the page on 127.0.0.1 (needed for live reflection and the quorum shelf).")
    s.add_argument("--port", type=int, default=DEFAULT_PORT)
    s.add_argument("--background", action="store_true", help="Start detached and return once it answers.")
    s.add_argument("--open", action="store_true", help="Open the page in a browser.")

    gs.add_parser("report", help="Structural report as JSON: health, bridges, gaps, orphans, near-duplicates.")

    c = gs.add_parser("check", help="Check one note (path or qualified id) against the graph.")
    c.add_argument("target", nargs="?", help="Note path or qualified id (not used with --format claude-hook).")
    c.add_argument("--format", choices=["text", "json", "claude-hook"], default="text",
                   help="claude-hook reads a PostToolUse event on stdin and prints hookSpecificOutput.")

    gs.add_parser("models", help="List configured models, whether they answer, and which are cloud.")

    d = gs.add_parser("deepen", help="Shelf → quorum pipeline: list | compose <sig|idx> | verdict <sig> <md>.")
    d.add_argument("args", nargs=argparse_remainder())

    m = gs.add_parser("migrate", help="Rewrite short note ids in the graph's state to qualified ids.")
    m.add_argument("--apply", action="store_true", help="Write the changes (default: dry run).")

    sn = gs.add_parser("snapshot", help="Record a compressed, deduplicated version of every graph source (JSON).")
    sn.add_argument("--agent", default="cli")
    sn.add_argument("--reason", default="", help="Why this version is worth keeping.")
    gs.add_parser("versions", help="List recorded snapshot versions (JSON).")
    v = gs.add_parser("verify", help="Restore a version in a temporary tree and check the rebuilt graph (JSON).")
    v.add_argument("version", nargs="?", help="Version name or unique prefix (default: latest).")
    r = gs.add_parser("restore", help="Write a version to an empty directory, verify it, print its env (JSON).")
    r.add_argument("version")
    r.add_argument("--to", required=True, help="New empty directory outside the live stores.")
    return gp


def argparse_remainder():
    import argparse
    return argparse.REMAINDER


def _url(port):
    return f"http://127.0.0.1:{port}/memory_graph.html"


def _server_up(port):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/verdicts",
                                 headers={"Host": f"127.0.0.1:{port}"})
    try:
        with urllib.request.urlopen(req, timeout=2) as r:
            json.loads(r.read().decode() or "null")
            return True
    except Exception:
        return False


def _port_taken(port):
    import socket
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def _open(url):
    import webbrowser
    if not webbrowser.open(url):
        print(f"Open {url} in a browser.")


def _serve(args):
    from . import core
    port = args.port
    if not os.path.exists(core.out_html()):
        print(f"No page at {core.out_html()} yet: run `agent-memory-bridge graph build` first.", file=sys.stderr)
        return 1
    if _server_up(port):
        print("already serving", _url(port))
    elif _port_taken(port):
        print(f"Port {port} is used by another program; pick another with --port.", file=sys.stderr)
        return 1
    elif args.background:
        os.makedirs(core.state_dir(), exist_ok=True)
        log = open(os.path.join(core.state_dir(), "server.log"), "ab")
        subprocess.Popen([sys.executable, "-m", "agent_memory_bridge.cli", "graph", "serve", "--port", str(port)],
                         stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
        for _ in range(50):
            if _server_up(port):
                break
            time.sleep(0.1)
        else:
            print(f"Server did not start; see {log.name}", file=sys.stderr)
            return 1
        print("serving", _url(port))
    else:
        from . import server
        print("serving", _url(port), "(Ctrl-C to stop)")
        if args.open:
            _open(_url(port))
        server.main(port)
        return 0
    if args.open:
        _open(_url(port))
    return 0


def run(args):
    cmd = args.graph_cmd
    if cmd in ("snapshot", "versions", "verify", "restore"):
        from .. import snapshots
        try:
            result = {"snapshot": lambda: snapshots.snapshot(args.agent, args.reason),
                      "versions": snapshots.versions,
                      "verify": lambda: snapshots.verify(args.version),
                      "restore": lambda: snapshots.restore(args.version, args.to)}[cmd]()
        except (ValueError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0 if not isinstance(result, dict) or result.get("ok", True) else 1
    if cmd == "build":
        from . import build
        st = build.build(out=args.out, no_spark=args.no_spark)
        if args.open:
            _open("file://" + st["out"])
        return 0
    if cmd == "serve":
        return _serve(args)
    if cmd == "report":
        from . import core
        print(json.dumps(core.analyze(), indent=2, ensure_ascii=False))
        return 0
    if cmd == "check":
        from . import check
        if args.format == "claude-hook":
            out = check.claude_hook(sys.stdin.read())
            if out:
                print(out)
            return 0
        if not args.target:
            print("check needs a note path or id", file=sys.stderr)
            return 2
        rep = check.check(args.target)
        if not rep:
            print(f"Not a note of the federated store: {args.target}", file=sys.stderr)
            return 1
        print(json.dumps(rep, indent=2, ensure_ascii=False) if args.format == "json"
              else (check.as_text(rep) or f'[memory-graph] "{rep["name"]}": nothing to report.'))
        return 0
    if cmd == "models":
        from . import config, core
        try:
            cfg = config.load()
        except config.ConfigError as e:
            print(f"{config.config_path()}: {e}", file=sys.stderr)
            return 1
        if not cfg["models"]:
            print(f"No models configured ({config.config_path()} missing or empty): "
                  "no spark, no live reflection. See \"Memory graph\" in the README for the format.")
            return 0
        print(f"config: {config.config_path()}")
        for name in cfg["models"]:
            st = core.model_status(name)
            print(f'{"ok " if st["reachable"] else "-- "}{"local" if st["local"] else "cloud"}  '
                  f'{name:<12} {",".join(st["roles"]) or "-":<14} {st["label"]}'
                  + (f'  ({st["note"]})' if st["note"] else ""))
        print("spark:", " → ".join(cfg["spark"]) or "off")
        return 0
    if cmd == "deepen":
        from . import deepen
        deepen.main(args.args)
        return 0
    if cmd == "migrate":
        from . import migrate
        return migrate.run(apply=args.apply)
    return 2
