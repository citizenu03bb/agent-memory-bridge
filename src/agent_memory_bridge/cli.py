"""Command-line interface for Agent Memory Bridge."""

import argparse
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
from typing import Dict, List
import yaml

from . import reviews
from .brief import brief
from .core import (
    AmbiguousMemoryError,
    MemoryNotFoundError,
    get_neutral_notes_dir,
    list_memories,
    parse_frontmatter,
    patch_frontmatter,
    read_memory,
    rebuild_neutral_index,
    record_memory,
    search_memories,
    serialize_frontmatter,
    validate_evidence,
)
from .graph.links import RELATIONS, memory_status


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-memory-bridge",
        description="Federated cross-agent persistent memory bridge.",
    )
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    bp = subparsers.add_parser("brief", help="Budgeted project context with sources and critical warnings.")
    bp.add_argument("--project", required=True)
    bp.add_argument("--task", required=True)
    bp.add_argument("--budget", type=int, default=1500)
    bp.add_argument("--format", choices=("text", "json"), default="text")

    # list
    subparsers.add_parser("list", help="List summary overview across all memory stores.")

    # search
    search_parser = subparsers.add_parser("search", help="Search across all memory stores.")
    search_parser.add_argument("query", help="Text or regex pattern to search for.")
    search_parser.add_argument("-s", "--case-sensitive", action="store_true", help="Case-sensitive search.")
    search_parser.add_argument("--regex", action="store_true", help="Treat query as a regular expression.")

    # read
    read_parser = subparsers.add_parser("read", help="Read full content of a memory file.")
    read_parser.add_argument("slug", help="Memory slug, qualified ID, or substring.")

    # record
    record = subparsers.add_parser("record", help="Record a new memory in the neutral store.")
    record.add_argument("--title", required=True)
    record.add_argument("--content", "--body", help="Body text. Defaults to stdin.")
    record.add_argument("--kind", default="fact", help="fact, preference, convention or attempt")
    attempt = subparsers.add_parser("record-attempt", help="Document a reusable observation.")
    attempt.add_argument("--tried", dest="title", required=True)
    attempt.add_argument("--outcome", dest="content", required=True)
    attempt.set_defaults(kind="attempt")
    for record_parser in (record, attempt):
        record_parser.add_argument("--agent", default="cli", help="Agent identifier (default: cli).")
        record_parser.add_argument("--tags", nargs="*", default=[], help="List of tags (or comma-separated).")
        record_parser.add_argument("--scope", default="shared", help="Scope: 'shared' or 'project:<id>'.")
        record_parser.add_argument("--evidence", required=record_parser is attempt, help="Verifiable external proof ('file:...', 'commit:...', 'user:...').")
        record_parser.add_argument("--links", nargs="*", default=[], help="Qualified ids of related memories (validated; adds a **Related:** line).")
        record_parser.add_argument("--context", required=record_parser is attempt)
        record_parser.add_argument("--hypothesis")
        record_parser.add_argument("--limits")
        record_parser.add_argument("--swap-test", choices=("yes", "no", "unsure"), default="unsure",
                                   help="Still true and useful to another agent? Default: draft.")

    review = subparsers.add_parser("review-attempt", help="Review an existing neutral attempt.")
    review.add_argument("node")
    review.add_argument("maturity", choices=("reproduced", "invalidated"))
    review.add_argument("--evidence", required=True)
    review.add_argument("--reason", required=True, help="Comparison or explicit refutation.")
    review.add_argument("--comparable", action="store_true", help="Confirm comparable conditions.")

    # link / unlink / links
    queue = subparsers.add_parser("review", help="Review possible obsolete memories (JSON).")
    actions = queue.add_subparsers(dest="action", required=True)
    scan = actions.add_parser("scan", help="Queue new suggestions for one qualified ID without linking.")
    scan.add_argument("node")
    scan.add_argument("--agent", default="cli")
    listing = actions.add_parser("list", help="List compact summaries in proposal order.")
    listing.add_argument("--status", choices=(*reviews.REVIEW_STATES, "all"), default="pending")
    listing.add_argument("--node", help="Filter by qualified memory ID.")
    listing.add_argument("--limit", type=int, default=10, help="1..100 (default 10)")
    listing.add_argument("--offset", type=int, default=0)
    show = actions.add_parser("show", help="Show history and source IDs. Use read to check both notes.")
    show.add_argument("review_id")
    for action, helptext in (("accept", "Create a critical link after checking both sources."),
                             ("reject", "Dismiss this pair until the content changes."),
                             ("defer", "Keep for later review under --status deferred.")):
        decision = actions.add_parser(action, help=helptext)
        decision.add_argument("review_id")
        decision.add_argument("--reason", required=True)
        decision.add_argument("--agent", default="cli")
        decision.add_argument("--evidence", help="What you checked: file:<path>#<line>, commit:<hash>, "
                              "'cmd:<command> -> <result>' or user:<instruction>. Required unless defer.")
        if action == "accept":
            decision.add_argument("--relation", choices=("supersedes", "contradicts"),
                                  help="Defaults to suggested link. Required for needs_context.")
            decision.add_argument("--replacement", help="Canonical ID of the newer authority for supersedes. "
                                  "Required unless likely_supersedes (default src).")

    for name, helptext in (("link", "Link two memories (append-only links.jsonl; a reason is required)."),
                           ("unlink", "Remove a link made with `link` (a reason is required).")):
        lp = subparsers.add_parser(name, help=helptext)
        lp.add_argument("src", help="Qualified id of the source memory.")
        lp.add_argument("dst", help="Qualified id of the target memory.")
        lp.add_argument("--reason", required=True, help="Why these two memories belong together (or no longer).")
        lp.add_argument("--agent", default="cli", help="Agent identifier (default: cli).")
        if name == "link":
            lp.add_argument("--relation", choices=RELATIONS, default="related",
                            help="supersedes means SRC replaces DST; contradicts is symmetric.")
    status = subparsers.add_parser("status", help="Resolve a memory's explicit critical links.")
    status.add_argument("id", help="Qualified memory id.")
    links_parser = subparsers.add_parser("links", help="List links made with `link`.")
    links_parser.add_argument("id", nargs="?", help="Only links touching this memory id.")

    # migrate
    migrate_parser = subparsers.add_parser("migrate", help="Audit and normalize frontmatters in neutral store.")
    migrate_parser.add_argument("--apply", action="store_true", help="Apply fixes to frontmatters and rebuild index.")

    # graph
    from .graph.cli import add_parser as add_graph_parser
    add_graph_parser(subparsers)

    return parser


def parse_tag_args(tags_raw: List[str]) -> List[str]:
    """Support both space-separated and comma-separated tags."""
    parsed: List[str] = []
    for item in tags_raw:
        if "," in item:
            for sub in item.split(","):
                clean = sub.strip()
                if clean:
                    parsed.append(clean)
        else:
            clean = item.strip()
            if clean:
                parsed.append(clean)
    return parsed


def main(argv: List[str] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.subcommand == "brief":
        try:
            print(brief(args.project, args.task, args.budget, args.format), end="")
            return 0
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    if args.subcommand == "list":
        print(list_memories())
        return 0

    elif args.subcommand == "search":
        case_sensitive = args.case_sensitive
        regex = args.regex
        print(search_memories(args.query, case_sensitive=case_sensitive, regex=regex))
        return 0

    elif args.subcommand == "status":
        try:
            print(json.dumps(memory_status(args.id), ensure_ascii=False))
            return 0
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1

    elif args.subcommand == "read":
        try:
            content = read_memory(args.slug, warn=True)
            print(content, end="" if content.endswith("\n") else "\n")
            return 0
        except (AmbiguousMemoryError, MemoryNotFoundError, ValueError) as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except Exception as e:
            print(f"Unexpected error: {e}", file=sys.stderr)
            return 1

    elif args.subcommand == "review":
        try:
            if args.action == "scan":
                result = reviews.scan(args.node, args.agent)
            elif args.action == "list":
                result = reviews.page(args.status, args.node, args.limit, args.offset)
            elif args.action == "show":
                result = reviews.get_review(args.review_id)
            else:
                result = reviews.decide_review(args.review_id, args.action, args.reason, args.agent,
                                               evidence=args.evidence,
                                               relation=getattr(args, "relation", None),
                                               replacement=getattr(args, "replacement", None))
            print(json.dumps(result, ensure_ascii=False))
            return 0
        except (ValueError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    elif args.subcommand == "review-attempt":
        from .attempts import review_attempt
        try:
            print(json.dumps(review_attempt(args.node, args.maturity, args.evidence,
                                            args.reason, args.comparable), ensure_ascii=False))
            return 0
        except (ValueError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    elif args.subcommand in ("record", "record-attempt"):
        content = args.content
        if not content and args.subcommand == "record":
            if sys.stdin.isatty():
                print("Enter memory content (Ctrl-D when finished):", file=sys.stderr)
            content = sys.stdin.read()

        if not content.strip():
            print("Error: Memory content cannot be empty.", file=sys.stderr)
            return 1

        tags = parse_tag_args(args.tags)
        try:
            res = record_memory(
                title=args.title,
                content=content,
                agent=args.agent,
                tags=tags,
                scope=args.scope,
                kind=args.kind,
                evidence=args.evidence,
                links=parse_tag_args(args.links),
                context=args.context, hypothesis=args.hypothesis, limits=args.limits,
                swap_test=args.swap_test,
            )
            for warning in res.get("warnings", []):
                print(warning, file=sys.stderr)
            if res["status"] == "draft":
                print(f"Draft only (not indexed): {res['file']}")
                return 0
            if res.get("maturity"):
                print("Maturity: " + res["maturity"])
            print("Recorded memory successfully.")
            print(f"File: {res['file']}")
            print(f"Slug: {res['filename']}")
            print(f"Scope: {res['scope']}")
            print(f"Kind: {res['kind']}")
            print(f"Evidence: {res['evidence']}")
            from .graph.check import report_text
            if notice := reviews.record_notice(res):
                print(notice)
            note = report_text(res.get("graph"))
            if note:
                print(note)
            return 0
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except Exception as e:
            print(f"Error recording memory: {e}", file=sys.stderr)
            return 1

    elif args.subcommand in ("link", "unlink"):
        from .graph import links as graph_links
        fn = graph_links.link if args.subcommand == "link" else graph_links.unlink
        try:
            opts = {"relation": args.relation} if args.subcommand == "link" else {}
            rec = fn(args.src, args.dst, reason=args.reason, agent=args.agent, **opts)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        verb = "Linked" if args.subcommand == "link" else "Unlinked"
        label = f" [{rec['relation']}]" if "relation" in rec else ""
        print(f"{verb}{label} {rec['src']} -> {rec['dst']} ({rec['reason']})")
        return 0

    elif args.subcommand == "links":
        from .graph.links import list_links
        rows = list_links(args.id)
        if not rows:
            print("No links.")
        for r in rows:
            print(f"{r['src']} -> {r['dst']}  [{r['relation']}, {r['agent']}, {r['ts'][:10]}] {r['reason']}")
        return 0

    elif args.subcommand == "graph":
        from .graph.cli import run as run_graph
        return run_graph(args)

    elif args.subcommand == "migrate":
        notes_dir = get_neutral_notes_dir(create=False)
        if not notes_dir.is_dir():
            print(f"Notes directory does not exist at {notes_dir}")
            return 0

        notes = sorted(notes_dir.glob("*.md"))
        print(f"Auditing {len(notes)} note(s) in {notes_dir}")
        updated_count = 0

        for n in notes:
            with open(n, "r", encoding="utf-8", newline="") as f:
                text = f.read().lstrip("\ufeff")
            meta, body = parse_frontmatter(text)
            if not meta and text.startswith("---"):
                print(f"  [SKIPPING] {n.name}: Malformed YAML frontmatter, skipping to prevent data loss.")
                continue

            missing = [k for k in ["scope", "kind", "evidence"] if k not in meta]
            evidence_invalid = False
            evidence_needs_canonicalization = False
            valid_existing_evidence = None

            if "evidence" in meta:
                try:
                    valid_existing_evidence = validate_evidence(meta["evidence"], allow_legacy=True)
                    if valid_existing_evidence != meta["evidence"]:
                        evidence_needs_canonicalization = True
                except ValueError:
                    evidence_invalid = True
                    missing.append("evidence (invalid)")

            if not missing and not evidence_invalid and not evidence_needs_canonicalization:
                continue

            updates: Dict[str, str] = {}
            if "scope" not in meta:
                updates["scope"] = "shared"
            if "kind" not in meta:
                updates["kind"] = "fact"

            if "evidence" not in meta:
                updates["evidence"] = "legacy:pre_bridge_unverified"
            elif evidence_invalid:
                raw_ev = meta.get("evidence")
                if raw_ev is None or str(raw_ev).strip().lower() in ("", "none"):
                    updates["evidence"] = "legacy:pre_bridge_unverified"
                else:
                    updates["evidence"] = f"legacy:pre_bridge_unverified (was: {str(raw_ev).strip()})"
            elif evidence_needs_canonicalization:
                missing.append("evidence (canonicalize)")
                updates["evidence"] = valid_existing_evidence

            action_label = "UPDATING" if args.apply else "WOULD UPDATE"
            print(f"  [{action_label}] {n.name} (fields to update: {missing})")
            if args.apply:
                orig_mode = stat.S_IMODE(n.stat().st_mode)
                try:
                    new_text = patch_frontmatter(text, updates)
                except Exception as err:
                    print(f"  [ERROR] Failed to patch frontmatter for {n.name}: {err}. Skipping to prevent data loss.", file=sys.stderr)
                    continue

                fd, tmp_str = tempfile.mkstemp(dir=notes_dir, prefix="mig_", suffix=".tmp")
                tmp_p = Path(tmp_str)
                try:
                    os.fchmod(fd, orig_mode)
                    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                        f.write(new_text)
                        f.flush()
                        os.fsync(f.fileno())
                    os.replace(tmp_p, n)
                    updated_count += 1
                except Exception:
                    if tmp_p.exists():
                        tmp_p.unlink()
                    raise

        if args.apply:
            rebuild_neutral_index()
            print(f"Migration applied: {updated_count} note(s) updated, index rebuilt.")
        else:
            print(f"Dry-run complete. Run with --apply to apply atomic updates.")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
