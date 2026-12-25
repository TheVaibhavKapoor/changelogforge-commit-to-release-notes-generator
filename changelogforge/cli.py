"""Command line entry point for changelogforge."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import tempfile
from pathlib import Path

from . import __version__
from .changelog import ChangelogError, insert_release, set_unreleased
from .config import Config, ConfigError, load_config, repo_url_problem
from .gitread import GitError, previous_tag, read_history, ref_label
from .render import render_json, render_markdown, render_release_body

EXAMPLES = """\
examples:
  changelogforge generate
  changelogforge generate --from v1.0.0 --to v1.1.0
  changelogforge generate --to v1.1.0
  changelogforge generate --from v1.0.0 --to HEAD --output RELEASE_NOTES.md
  changelogforge generate --from v1.0.0 --to HEAD --json
  changelogforge generate --to v1.1.0 --changelog CHANGELOG.md --dry-run
  changelogforge generate --to v1.1.0 --changelog CHANGELOG.md --date 2026-02-03
  changelogforge generate --changelog CHANGELOG.md --unreleased
  changelogforge generate --from v1.0.0 --to v1.1.0 \\
      --repo-url https://github.com/acme/app
  changelogforge check --from v1.0.0 --to HEAD
  changelogforge check --from v1.0.0 --json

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
    parser.add_argument(
        "--from",
        dest="from_ref",
        metavar="REF",
        help="start ref, excluded from output (default: the newest tag before --to)",
    )
    parser.add_argument(
        "--to",
        dest="to_ref",
        default="HEAD",
        metavar="REF",
        help="end ref, included in output (default: HEAD)",
    )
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
    write_group = generate.add_mutually_exclusive_group()
    write_group.add_argument(
        "-o", "--output", metavar="PATH", help="write to this file instead of stdout"
    )
    write_group.add_argument(
        "--changelog",
        metavar="PATH",
        help="insert the release into this existing CHANGELOG.md, above the older releases",
    )
    generate.add_argument("--json", action="store_true", help="emit JSON instead of markdown")
    generate.add_argument("--repo-url", help="base URL used to link commit SHAs, e.g. https://github.com/acme/app")
    generate.add_argument(
        "--release-version",
        metavar="VERSION",
        help=(
            "heading version for --changelog (default: the --to ref when it is a tag "
            "name); one line, brackets optional"
        ),
    )
    generate.add_argument(
        "--date",
        metavar="YYYY-MM-DD",
        help="release date for the --changelog heading (default: today, UTC)",
    )
    generate.add_argument(
        "--unreleased",
        action="store_true",
        help=(
            "with --changelog: refresh the [Unreleased] section from the newest tag to --to, "
            "instead of adding a release"
        ),
    )
    generate.add_argument(
        "--dry-run",
        action="store_true",
        help="with --changelog: print the release section and write nothing",
    )
    _add_common_args(generate)

    check = subparsers.add_parser(
        "check",
        help="verify every commit in a range is a known Conventional Commit type",
        description="List commits whose subject is not a conventional commit of a configured type.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _add_common_args(check)
    check.add_argument(
        "--json",
        action="store_true",
        help="emit the problems as JSON on stdout, with nothing on stderr",
    )
    return parser


def _read_config(args: argparse.Namespace) -> Config:
    explicit = Path(args.config) if args.config else None
    return load_config(Path(args.repo), explicit)


def _fail(exc: Exception) -> int:
    print(f"changelogforge: {exc}", file=sys.stderr)
    return 2


def _empty_path_problem(args: argparse.Namespace) -> str | None:
    """Refuse an explicitly empty path option instead of treating it as omitted."""
    for flag, dest, expected in (
        ("--repo", "repo", "a path to a git repository"),
        ("--config", "config", "a config file path"),
        ("--output", "output", "an output file path"),
        ("--changelog", "changelog", "a changelog file path"),
    ):
        value = getattr(args, dest, None)
        if value == "":
            return f"{flag} needs {expected}, got an empty value"
    return None


def _generate(args: argparse.Namespace) -> int:
    problem = _empty_path_problem(args) or _release_option_problem(args)
    if problem:
        print(f"changelogforge: {problem}", file=sys.stderr)
        return 2

    if args.repo_url is not None:
        problem = repo_url_problem(args.repo_url)
        if problem:
            print(f"changelogforge: --repo-url {problem}", file=sys.stderr)
            return 2

    release_date = None
    if args.date is not None:
        try:
            release_date = datetime.date.fromisoformat(args.date)
        except ValueError:
            print(
                f"changelogforge: --date takes a calendar date like 2026-02-03, got {args.date!r}",
                file=sys.stderr,
            )
            return 2

    changelog_path = None
    if args.changelog:
        changelog_path = Path(args.changelog)
        if not changelog_path.is_file():
            if changelog_path.is_dir():
                print(
                    f"changelogforge: {changelog_path} is a directory; "
                    "point --changelog at a file such as CHANGELOG.md",
                    file=sys.stderr,
                )
            else:
                print(
                    f"changelogforge: {changelog_path} does not exist; "
                    "create it first, or use --output to write a new file",
                    file=sys.stderr,
                )
            return 2

    try:
        config = _read_config(args)
        from_ref = (
            args.from_ref
            if args.from_ref is not None
            else previous_tag(Path(args.repo), args.to_ref)
        )
        commits = read_history(
            Path(args.repo),
            from_ref,
            args.to_ref,
            include_merges=args.include_merges,
        )
    except (GitError, ValueError, ConfigError) as exc:
        return _fail(exc)

    version = None
    if changelog_path is not None and not args.unreleased:
        label = ref_label(args.repo, args.to_ref)
        if args.release_version is not None:
            version = args.release_version
        else:
            version = label or args.to_ref
        if (
            args.release_version is None
            and label is None
            and _looks_like_commit_id(version)
        ):
            print(
                "changelogforge: --to is a commit id or HEAD, so the release "
                "heading needs --release-version",
                file=sys.stderr,
            )
            return 2
        try:
            version = _heading_version(version)
        except ValueError as exc:
            print(f"changelogforge: {exc}", file=sys.stderr)
            return 2

    repo_url = args.repo_url or config.repo_url
    grouping = {
        "sections": config.sections,
        "ignore": config.ignore,
        "other_title": config.other_title,
    }

    if changelog_path is not None:
        if args.unreleased:
            return _write_unreleased(
                args=args,
                path=changelog_path,
                commits=commits,
                repo_url=repo_url,
                grouping=grouping,
            )
        return _write_changelog(
            args=args,
            path=changelog_path,
            version=version,
            release_date=release_date or _utc_today(),
            commits=commits,
            repo_url=repo_url,
            grouping=grouping,
        )

    if args.json:
        text = json.dumps(
            render_json(commits, from_ref=from_ref, to_ref=args.to_ref, **grouping),
            indent=2,
            ensure_ascii=False,
        ) + "\n"
    else:
        text = render_markdown(
            commits,
            from_ref=from_ref,
            to_ref=args.to_ref,
            repo_url=repo_url,
            **grouping,
        )

    if args.output:
        try:
            _write_bytes_in_place_of(Path(args.output), text.encode("utf-8"))
        except OSError as exc:
            print(f"changelogforge: cannot write {args.output}: {exc}", file=sys.stderr)
            return 1
        return 0

    sys.stdout.write(text)
    return 0


def _utc_today() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def _looks_like_commit_id(ref: str) -> bool:
    return ref.upper() == "HEAD" or bool(re.fullmatch(r"[0-9a-fA-F]{4,40}", ref))


def _heading_version(value: str) -> str:
    """The text that goes inside ``## [...]``, or ``ValueError`` if it cannot.

    A bracketed value such as ``[v1.1.0]`` is unwrapped, so it is not written
    as ``## [[v1.1.0]]``; a value with a newline or a stray bracket is refused
    instead of silently splitting the heading into several lines.
    """
    version = value.strip()
    if len(version) >= 2 and version.startswith("[") and version.endswith("]"):
        version = version[1:-1].strip()
    if not version:
        raise ValueError(
            "--release-version must name a version, got an empty value; write it like v1.1.0"
        )
    if version.lower() == "unreleased":
        raise ValueError(
            f"--release-version cannot be {version!r}: Unreleased is not a version, "
            "and a release date on it would be wrong; use --unreleased to refresh "
            "the Unreleased section instead"
        )
    bad = sorted({ch for ch in version if ch in "[]" or ord(ch) < 0x20 or ord(ch) == 0x7F})
    if bad:
        found = ", ".join(repr(ch) for ch in bad)
        raise ValueError(
            f"--release-version must be one line without brackets, got {value!r} "
            f"({found}); write it like v1.1.0"
        )
    return version


def _release_option_problem(args: argparse.Namespace) -> str | None:
    """Explain a flag combination that cannot work, or return None."""
    if args.unreleased and args.changelog is None:
        return "--unreleased only applies with --changelog"
    if args.unreleased:
        for flag, value in (
            ("--release-version", args.release_version),
            ("--date", args.date),
        ):
            if value is not None:
                return f"{flag} cannot be combined with --unreleased; it has no heading or date"
    if args.changelog is None:
        for flag, value in (
            ("--release-version", args.release_version),
            ("--date", args.date),
        ):
            if value is not None:
                return f"{flag} only applies with --changelog"
        if args.dry_run:
            return "--dry-run only applies with --changelog"
        return None
    if args.json:
        return "--json cannot be combined with --changelog; the changelog is always markdown"
    return None


BOM = b"\xef\xbb\xbf"


class ChangelogFileError(Exception):
    """Raised when CHANGELOG.md cannot be read as UTF-8 text."""


def _read_changelog_file(path: Path) -> tuple[str, bool]:
    """Read the changelog as text, keeping CRLF and noting a leading BOM."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ChangelogFileError(f"cannot read {path}: {exc}") from exc
    has_bom = data.startswith(BOM)
    try:
        text = data[len(BOM):].decode("utf-8") if has_bom else data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ChangelogFileError(
            f"cannot read {path}: it is not valid UTF-8 ({exc.reason} at byte {exc.start}); "
            "save it as UTF-8 and retry"
        ) from exc
    return text, has_bom


def _new_file_mode() -> int:
    """The mode plain ``open()`` would create, honouring the process umask."""
    umask = os.umask(0)
    os.umask(umask)
    return 0o666 & ~umask


def _write_bytes_in_place_of(path: Path, data: bytes) -> None:
    """Replace ``path`` with ``data`` through a temporary file beside it.

    The old file is left untouched if anything fails, and no temporary file
    survives a failure, so an interrupted run cannot truncate a changelog.
    """
    target = Path(os.path.realpath(path))
    try:
        mode = target.stat().st_mode & 0o7777
    except FileNotFoundError:
        mode = _new_file_mode()
    descriptor, name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, target)
    except BaseException:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise


def _changelog_bytes(text: str, *, bom: bool) -> bytes:
    """The exact bytes a changelog file would hold: optional BOM, then UTF-8."""
    return (BOM if bom else b"") + text.encode("utf-8")


def _print_changelog_bytes(data: bytes) -> None:
    """Print the same bytes a write would store, whatever stdout's encoding is."""
    stream = getattr(sys.stdout, "buffer", None)
    if stream is None:
        sys.stdout.write(data.decode("utf-8"))
        return
    stream.write(data)
    stream.flush()


def _write_changelog_file(path: Path, text: str, *, bom: bool) -> None:
    """Write the text back byte for byte, restoring a BOM if the file had one."""
    _write_bytes_in_place_of(path, _changelog_bytes(text, bom=bom))


def _write_changelog(
    *,
    args: argparse.Namespace,
    path: Path,
    version: str,
    release_date: datetime.date,
    commits,
    repo_url: str | None,
    grouping: dict,
) -> int:
    body = render_release_body(commits, repo_url=repo_url, heading_level=3, **grouping)
    if not body:
        print(
            f"changelogforge: no user-facing changes in this range, {path} was not changed",
            file=sys.stderr,
        )
        return 0

    try:
        existing, has_bom = _read_changelog_file(path)
    except ChangelogFileError as exc:
        print(f"changelogforge: {exc}", file=sys.stderr)
        return 1

    try:
        updated = insert_release(
            existing, version=version, date=release_date.isoformat(), body=body
        )
    except ChangelogError as exc:
        print(f"changelogforge: {exc}: {path}", file=sys.stderr)
        return 1

    if args.dry_run:
        _print_changelog_bytes(_changelog_bytes(updated, bom=has_bom))
        print(f"changelogforge: dry run, {path} was not written", file=sys.stderr)
        return 0

    try:
        _write_changelog_file(path, updated, bom=has_bom)
    except OSError as exc:
        print(f"changelogforge: cannot write {path}: {exc}", file=sys.stderr)
        return 1
    return 0


def _write_unreleased(
    *,
    args: argparse.Namespace,
    path: Path,
    commits,
    repo_url: str | None,
    grouping: dict,
) -> int:
    body = render_release_body(commits, repo_url=repo_url, heading_level=3, **grouping)
    if not body:
        print(
            f"changelogforge: no user-facing changes in this range, {path} was not changed",
            file=sys.stderr,
        )
        return 0

    try:
        existing, has_bom = _read_changelog_file(path)
    except ChangelogFileError as exc:
        print(f"changelogforge: {exc}", file=sys.stderr)
        return 1

    updated = set_unreleased(existing, body=body)

    if args.dry_run:
        _print_changelog_bytes(_changelog_bytes(updated, bom=has_bom))
        print(f"changelogforge: dry run, {path} was not written", file=sys.stderr)
        return 0

    try:
        _write_changelog_file(path, updated, bom=has_bom)
    except OSError as exc:
        print(f"changelogforge: cannot write {path}: {exc}", file=sys.stderr)
        return 1
    return 0


def _check(args: argparse.Namespace) -> int:
    """Report commits a `generate` run would put under "Other Changes"."""
    problem = _empty_path_problem(args)
    if problem:
        print(f"changelogforge: {problem}", file=sys.stderr)
        return 2
    try:
        config = _read_config(args)
        from_ref = (
            args.from_ref
            if args.from_ref is not None
            else previous_tag(Path(args.repo), args.to_ref)
        )
        commits = read_history(
            Path(args.repo),
            from_ref,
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
    if args.json:
        return _check_json(commits, problems, from_ref=from_ref, to_ref=args.to_ref)
    if not problems:
        return 0

    for commit in problems:
        reason = _check_reason(commit)
        print(f"{commit.short_sha}  {commit.description}  [{reason}]")
    print(
        f"changelogforge: {len(problems)} of {len(commits)} commits in "
        f"{from_ref}..{args.to_ref} need a known type",
        file=sys.stderr,
    )
    return 1


def _check_reason(commit) -> str:
    return "no conventional type" if commit.type is None else f"unknown type {commit.type!r}"


def _check_json(commits, problems, *, from_ref: str, to_ref: str) -> int:
    payload = {
        "from": from_ref,
        "to": to_ref,
        "commit_count": len(commits),
        "problem_count": len(problems),
        "problems": [
            {
                "sha": commit.sha,
                "short_sha": commit.short_sha,
                "type": commit.type,
                "scope": commit.scope,
                "description": commit.description,
                "reason": _check_reason(commit),
            }
            for commit in problems
        ],
    }
    sys.stdout.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    return 1 if problems else 0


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
