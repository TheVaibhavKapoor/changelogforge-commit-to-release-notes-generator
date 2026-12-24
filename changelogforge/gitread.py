"""Reading a commit range out of a local git repository."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .commits import Commit, parse_commit

FIELD_SEP = "\x1f"
RECORD_SEP = "\x00"

# One (name, git placeholder) pair per field of a log record, in the order they
# are emitted. The format string and the parser both derive from this list, so
# the two cannot drift apart.
LOG_FIELDS = (
    ("sha", "%H"),
    ("short_sha", "%h"),
    ("parents", "%P"),
    ("author", "%an"),
    ("date", "%aI"),
    ("message", "%B"),
)
LOG_FORMAT = FIELD_SEP.join(placeholder for _name, placeholder in LOG_FIELDS)

# C0 controls other than tab and newline only ever arrive inside a commit
# message; they cannot be rendered and would collide with our separators. The
# whole message is the last field of a record, so a separator inside it cannot
# shift the fields around it, and cleaning happens before subject/body are
# split apart.
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f]")
_CONTROL_BETWEEN_WORDS = re.compile(r"(?<=\S)[\x00-\x08\x0b-\x1f](?=\S)")


def _clean(text: str) -> str:
    text = _CONTROL_BETWEEN_WORDS.sub(" ", text)
    return _CONTROL.sub("", text)


def _split_message(message: str) -> tuple[str, str]:
    """Split a commit message the way git reports ``%s`` and ``%b``.

    The first paragraph is the subject, with its lines joined by single
    spaces; everything after the blank line that ends it is the body.
    """
    lines = message.strip("\n").split("\n")
    end = 0
    while end < len(lines) and lines[end].strip():
        end += 1
    subject = " ".join(line.strip() for line in lines[:end])
    body = "\n".join(lines[end:]).strip("\n")
    return subject, body


class GitError(Exception):
    """Raised when git itself cannot answer the request."""


def _git(repo: Path, args: list[str], timeout: float = 60.0) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=str(repo),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:  # pragma: no cover - environment dependent
        raise GitError("git executable not found on PATH") from exc
    except subprocess.TimeoutExpired as exc:
        raise GitError(f"git {args[0]} timed out after {timeout:g}s") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise GitError(detail or f"git {args[0]} failed with exit code {result.returncode}")
    return result.stdout


def rev_parse(repo: Path, ref: str) -> str:
    """Resolve ``ref`` to a full commit SHA, or raise ``GitError``."""
    repo = Path(repo)
    if not repo.is_dir():
        raise GitError(f"repository path does not exist: {repo}")
    try:
        return _git(repo, ["rev-parse", "--verify", f"{ref}^{{commit}}"]).strip()
    except GitError as exc:
        raise GitError(f"cannot resolve git ref '{ref}': {exc}") from exc


def _ref_exists(repo: Path, full_ref: str) -> bool:
    try:
        _git(Path(repo), ["show-ref", "--verify", "--quiet", full_ref], timeout=10.0)
    except GitError:
        return False
    return True


def tag_name(repo: Path, ref: str) -> str | None:
    """Return the tag name ``ref`` spells (``v1.0`` or ``refs/tags/v1.0``), else None."""
    name = ref[len("refs/tags/"):] if ref.startswith("refs/tags/") else ref
    if not name or not _ref_exists(repo, f"refs/tags/{name}"):
        return None
    return name


def is_tag(repo: Path, ref: str) -> bool:
    """True when ``ref`` names a tag in ``repo``."""
    return tag_name(repo, ref) is not None


_PEEL = re.compile(r"(?:\^\{\w*\})+$")


def ref_label(repo: Path, ref: str) -> str | None:
    """Return the bare tag or branch name ``ref`` spells, else None.

    Accepts a bare name, the full ``refs/tags/NAME`` and ``refs/heads/NAME``
    spellings, the short ``tags/NAME`` and ``heads/NAME`` forms git also
    resolves, and a peeled ref such as ``v1.0^{}`` or ``v1.0^{commit}``.
    Remote-tracking refs (``origin/main``, ``refs/remotes/origin/main``,
    ``remotes/origin/main``) yield the branch part (``main``, or
    ``release/2.0`` for ``origin/release/2.0``); a remote ``HEAD`` yields None.
    A bare name that is both a tag and a branch counts as the tag, matching
    how ``git rev-parse`` picks the ref.
    """
    peeled = _PEEL.sub("", ref)
    for prefix, namespace in (
        ("refs/tags/", "refs/tags/"),
        ("tags/", "refs/tags/"),
        ("refs/heads/", "refs/heads/"),
        ("heads/", "refs/heads/"),
    ):
        if peeled.startswith(prefix):
            name = peeled[len(prefix):]
            if not name or not _ref_exists(repo, f"{namespace}{name}"):
                return None
            return name
    tag = tag_name(repo, peeled)
    if tag is not None:
        return tag
    if peeled and _ref_exists(repo, f"refs/heads/{peeled}"):
        return peeled
    for prefix in ("refs/remotes/", "remotes/"):
        if peeled.startswith(prefix):
            return _remote_branch(repo, peeled[len(prefix):])
    return _remote_branch(repo, peeled)


def _remote_branch(repo: Path, remainder: str) -> str | None:
    """Return the branch name of a remote-tracking ref ``REMOTE/BRANCH``."""
    remote, sep, branch = remainder.partition("/")
    if not sep or not remote or not branch or branch == "HEAD":
        return None
    if not _ref_exists(repo, f"refs/remotes/{remote}/{branch}"):
        return None
    return branch


def _describe(repo: Path, ref: str) -> str | None:
    """Return the newest tag reachable from ``ref``, or None when there is none."""
    try:
        return _git(repo, ["describe", "--tags", "--abbrev=0", ref]).strip() or None
    except GitError as exc:
        if "No names found" in str(exc) or "cannot describe" in str(exc):
            return None
        if "unknown revision" in str(exc) or "ambiguous argument" in str(exc):
            return None
        if "Not a valid object name" in str(exc):
            return None
        raise


def previous_tag(repo: Path, to_ref: str) -> str:
    """Return the newest tag before ``to_ref``, so ``tag..to_ref`` is the next release.

    Raises ``GitError`` when there is no such tag, or when more than one tag
    points at it, so the caller can ask for an explicit ``--from``.
    """
    repo = Path(repo)
    tip = rev_parse(repo, to_ref)
    tip_tags = _tags_at(repo, tip)
    if len(tip_tags) > 1:
        listed = ", ".join(tip_tags)
        raise GitError(
            f"more than one tag points at '{to_ref}' ({listed}); pass --from explicitly"
        )
    tag = _describe(repo, to_ref)
    if tag is None:
        raise GitError(f"no tag is reachable from '{to_ref}'; pass --from explicitly")

    if rev_parse(repo, tag) == tip:
        try:
            tag = _describe(repo, f"{to_ref}^")
        except GitError as exc:
            raise GitError(f"cannot look for the previous tag before '{to_ref}': {exc}") from exc
        if tag is None:
            raise GitError(
                f"'{to_ref}' is the only tag reachable from it; pass --from explicitly"
            )

    candidates = _tags_at(repo, tag)
    if len(candidates) > 1:
        listed = ", ".join(candidates)
        raise GitError(
            f"more than one tag points at the previous release ({listed}); pass --from explicitly"
        )
    return tag


def _tags_at(repo: Path, tag: str) -> list[str]:
    sha = rev_parse(repo, tag)
    return [name for name in _git(repo, ["tag", "--points-at", sha]).split() if name]


def read_history(
    repo: Path,
    from_ref: str,
    to_ref: str,
    *,
    include_merges: bool = False,
) -> list[Commit]:
    """Return commits in ``from_ref..to_ref``, oldest first.

    Merge commits are skipped unless ``include_merges`` is set.
    """
    rev_parse(repo, from_ref)
    rev_parse(repo, to_ref)
    raw = _git(
        Path(repo),
        ["log", "-z", f"--format={LOG_FORMAT}", "--no-color", f"{from_ref}..{to_ref}"],
    )
    commits: list[Commit] = []
    for record in raw.split(RECORD_SEP):
        record = record.strip("\n")
        if not record:
            continue
        fields = record.split(FIELD_SEP, len(LOG_FIELDS) - 1)
        if len(fields) != len(LOG_FIELDS):
            raise GitError("unexpected git log output; the repository may need 'git gc' or git is broken")
        record_fields = dict(zip((name for name, _ in LOG_FIELDS), fields))
        subject, body = _split_message(_clean(record_fields["message"]))
        subject = subject.strip()
        body = body.strip()
        parents = record_fields["parents"]
        is_merge = len([p for p in parents.split() if p]) > 1
        if is_merge and not include_merges:
            continue
        commits.append(
            parse_commit(
                sha=record_fields["sha"],
                short_sha=record_fields["short_sha"],
                subject=subject,
                body=body.strip(),
                author=record_fields["author"],
                date=record_fields["date"],
                is_merge=is_merge,
            )
        )
    commits.reverse()
    return commits
