"""Standalone CLI for a11y-stick-mcp."""

import argparse
import json
import sys
from typing import List, Optional

from . import __version__
from .auditor import audit_path
from .rules import list_rules
from .server import serve_stdio


def _print_text_summary(summary) -> None:
    print(f"Target        : {summary['path']}")
    print(f"Files scanned : {summary['files_scanned']}")
    print(f"Score         : {summary['average_score']}/100 (Grade {summary['grade']})")
    print(f"Total issues  : {summary['total_issues']}")
    for report in summary["reports"]:
        print(f"\n== {report['source']} | {report['score']}/100 (Grade {report['grade']}) ==")
        if not report["findings"]:
            print("  OK: No keyboard or mouth-stick accessibility issues detected.")
            continue
        for f in report["findings"]:
            print(f"  L{f['line']:<4} [{f['severity'].upper()}] {f['rule_id']} ({f['wcag']})")
            print(f"        {f['message']}")
            print(f"        Snippet: {f['snippet']}")
            print(f"        Fix    : {f['fix']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="a11y-stick",
        description=(
            "Audit HTML/web apps for keyboard-only, single-switch, and mouth-stick "
            "accessibility (WCAG 2.2), or launch the MCP stdio server."
        ),
    )
    parser.add_argument("--version", action="version", version=f"a11y-stick-mcp {__version__}")
    sub = parser.add_subparsers(dest="subcommand")

    p_audit = sub.add_parser("audit", help="Audit an HTML/template file or directory.")
    p_audit.add_argument("path", help="File or directory path to audit.")
    p_audit.add_argument("--json", action="store_true", help="Output structured JSON report.")
    p_audit.add_argument(
        "--fail-below",
        type=int,
        default=None,
        help="Exit with code 1 if average score is below this threshold (0-100).",
    )

    sub.add_parser("rules", help="List all built-in accessibility rules.")
    sub.add_parser("serve", help="Run the MCP JSON-RPC 2.0 server over stdio.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.subcommand == "rules":
        for rule in list_rules():
            print(f"[{rule['severity'].upper():<8}] {rule['id']:<22} {rule['wcag']}")
            print(f"           {rule['title']}")
            print(f"           Fix: {rule['fix']}")
        return 0

    if args.subcommand == "serve":
        return serve_stdio()

    if args.subcommand == "audit":
        try:
            summary = audit_path(args.path)
        except FileNotFoundError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(summary, indent=2, ensure_ascii=False))
        else:
            _print_text_summary(summary)
        if args.fail_below is not None and summary["average_score"] < args.fail_below:
            return 1
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
