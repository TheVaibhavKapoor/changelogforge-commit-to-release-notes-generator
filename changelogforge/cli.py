"""Command line entry point for changelogforge."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .gitread import GitError, read_history
from .render import render_json, render_markdown

EXAMPLES = """\
examples:
  changelogforge generate --from v1.0.0 --to v1.1.0
  changelogforge generate --from v1.0.0 --to HEAD --output RELEASE_NOTES.md
  changelogforge generate --from v1.0.0 --to HEAD --json
  changelogforge generate --from v1.0.0 --to v1.1.0 \\
      --repo-url https://github.com/acme/app

exit codes:
  0  release notes written
  1  output could not be written
  2  bad arguments, unknown ref, or not a git repository
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="changelogforge",
        description="Turn the git history between two refs into release notes, offline.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"changelogforge {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="command")

    generate = subparsers.add_parser(
        "generate",
        help="write release notes for a ref range",
        description="Group commits in FROM..TO by Conventional Commit type and render release notes.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    generate.add_argument("--repo", default=".", help="path to the git repository (default: .)")
    generate.add_argument("--from", dest="from_ref", required=True, metavar="REF", help="start ref, excluded from output")
    generate.add_argument("--to", dest="to_ref", required=True, metavar="REF", help="end ref, included in output")
    generate.add_argument("-o", "--output", help="write to this file instead of stdout")
    generate.add_argument("--json", action="store_true", help="emit JSON instead of markdown")
    generate.add_argument("--repo-url", help="base URL used to link commit SHAs, e.g. https://github.com/acme/app")
    generate.add_argument("--include-merges", action="store_true", help="include merge commits (skipped by default)")
    return parser


def _generate(args: argparse.Namespace) -> int:
    try:
        commits = read_history(
            Path(args.repo),
            args.from_ref,
            args.to_ref,
            include_merges=args.include_merges,
        )
    except (GitError, ValueError) as exc:
        print(f"changelogforge: {exc}", file=sys.stderr)
        return 2

    if args.json:
        text = json.dumps(
            render_json(commits, from_ref=args.from_ref, to_ref=args.to_ref),
            indent=2,
            ensure_ascii=False,
        ) + "\n"
    else:
        text = render_markdown(
            commits,
            from_ref=args.from_ref,
            to_ref=args.to_ref,
            repo_url=args.repo_url,
        )

    if args.output:
        try:
            Path(args.output).write_text(text, encoding="utf-8")
        except OSError as exc:
            print(f"changelogforge: cannot write {args.output}: {exc}", file=sys.stderr)
            return 1
        return 0

    sys.stdout.write(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "generate":
        return _generate(args)
    parser.error(f"unknown command: {args.command}")  # pragma: no cover - argparse guards this
    return 2


def run() -> None:
    raise SystemExit(main())
