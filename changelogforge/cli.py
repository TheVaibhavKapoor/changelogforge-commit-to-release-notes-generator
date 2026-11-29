"""Command line entry point for changelogforge."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import Config, ConfigError, load_config
from .gitread import GitError, read_history
from .render import render_json, render_markdown

EXAMPLES = """\
examples:
  changelogforge generate --from v1.0.0 --to v1.1.0
  changelogforge generate --from v1.0.0 --to HEAD --output RELEASE_NOTES.md
  changelogforge generate --from v1.0.0 --to HEAD --json
  changelogforge generate --from v1.0.0 --to v1.1.0 \\
      --repo-url https://github.com/acme/app
  changelogforge check --from v1.0.0 --to HEAD

settings:
  .changelogforge.toml in the repository root (or --config PATH):
    repo_url = "https://github.com/acme/app"
    ignore = ["chore", "ci"]
    [sections]
    feat = "New Features"
    fix = "Fixes"
  Section order is file order. A breaking change is always listed, even
  for an ignored type.

exit codes:
  0  release notes written / history check passed
  1  output could not be written / history check found problems
  2  bad arguments, bad config, unknown ref, or not a git repository
"""


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repo", default=".", help="path to the git repository (default: .)")
    parser.add_argument(
        "--config",
        help="config file to use instead of .changelogforge.toml in the repository root",
    )
    parser.add_argument("--from", dest="from_ref", required=True, metavar="REF", help="start ref, excluded from output")
    parser.add_argument("--to", dest="to_ref", required=True, metavar="REF", help="end ref, included in output")
    parser.add_argument("--include-merges", action="store_true", help="include merge commits (skipped by default)")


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
    generate.add_argument("-o", "--output", help="write to this file instead of stdout")
    generate.add_argument("--json", action="store_true", help="emit JSON instead of markdown")
    generate.add_argument("--repo-url", help="base URL used to link commit SHAs, e.g. https://github.com/acme/app")
    _add_common_args(generate)

    check = subparsers.add_parser(
        "check",
        help="verify every commit in a range is a known Conventional Commit type",
        description="List commits whose subject is not a conventional commit of a configured type.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _add_common_args(check)
    return parser


def _read_config(args: argparse.Namespace) -> Config:
    explicit = Path(args.config) if args.config else None
    return load_config(Path(args.repo), explicit)


def _fail(exc: Exception) -> int:
    print(f"changelogforge: {exc}", file=sys.stderr)
    return 2


def _generate(args: argparse.Namespace) -> int:
    try:
        config = _read_config(args)
        commits = read_history(
            Path(args.repo),
            args.from_ref,
            args.to_ref,
            include_merges=args.include_merges,
        )
    except (GitError, ValueError, ConfigError) as exc:
        return _fail(exc)

    repo_url = args.repo_url or config.repo_url
    grouping = {
        "sections": config.sections,
        "ignore": config.ignore,
        "other_title": config.other_title,
    }

    if args.json:
        text = json.dumps(
            render_json(commits, from_ref=args.from_ref, to_ref=args.to_ref, **grouping),
            indent=2,
            ensure_ascii=False,
        ) + "\n"
    else:
        text = render_markdown(
            commits,
            from_ref=args.from_ref,
            to_ref=args.to_ref,
            repo_url=repo_url,
            **grouping,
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


def _check(args: argparse.Namespace) -> int:
    """Report commits a `generate` run would put under "Other Changes"."""
    try:
        config = _read_config(args)
        commits = read_history(
            Path(args.repo),
            args.from_ref,
            args.to_ref,
            include_merges=args.include_merges,
        )
    except (GitError, ValueError, ConfigError) as exc:
        return _fail(exc)

    known = config.known_types
    problems = [
        commit
        for commit in commits
        if not commit.breaking and (commit.type is None or commit.type not in known)
    ]
    if not problems:
        return 0

    for commit in problems:
        reason = "no conventional type" if commit.type is None else f"unknown type {commit.type!r}"
        print(f"{commit.short_sha}  {commit.description}  [{reason}]")
    print(
        f"changelogforge: {len(problems)} of {len(commits)} commits in "
        f"{args.from_ref}..{args.to_ref} need a known type",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "generate":
        return _generate(args)
    if args.command == "check":
        return _check(args)
    parser.error(f"unknown command: {args.command}")  # pragma: no cover - argparse guards this
    return 2


def run() -> None:
    raise SystemExit(main())
