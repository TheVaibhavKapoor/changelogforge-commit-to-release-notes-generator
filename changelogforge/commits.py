"""Parsing of a single commit subject/body into release-note facts."""

from __future__ import annotations

import re
from dataclasses import dataclass

CONVENTIONAL_RE = re.compile(
    r"^(?P<type>[A-Za-z][A-Za-z0-9_-]*)(?:\((?P<scope>[^()]+)\))?(?P<bang>!)?:\s+(?P<desc>.+)$"
)
PR_SUFFIX_RE = re.compile(r"^(?P<desc>.*?)\s*\(#(?P<pr>\d+)\)$")
MERGE_PR_RE = re.compile(r"^Merge pull request #(?P<pr>\d+)\b")
BREAKING_FOOTER_RE = re.compile(r"^BREAKING[ -]CHANGE:\s*(?P<note>.*)$", re.IGNORECASE | re.MULTILINE)


@dataclass(frozen=True)
class Commit:
    sha: str
    short_sha: str
    subject: str
    body: str
    author: str
    date: str
    type: str | None
    scope: str | None
    description: str
    breaking: bool
    pr_number: int | None
    is_merge: bool
    breaking_note: str | None


def _breaking_note(body: str) -> str | None:
    match = BREAKING_FOOTER_RE.search(body or "")
    if not match:
        return None
    return match.group("note").strip() or None


def parse_commit(
    *,
    sha: str,
    short_sha: str,
    subject: str,
    body: str = "",
    author: str = "",
    date: str = "",
    is_merge: bool = False,
) -> Commit:
    """Turn one commit into a ``Commit``.

    Raises ``ValueError`` when the subject is blank: a commit without a
    subject cannot be described in release notes.
    """
    subject = (subject or "").strip().splitlines()[0].strip() if (subject or "").strip() else ""
    if not subject:
        raise ValueError("commit subject must not be empty")

    pr_number = None
    merge_match = MERGE_PR_RE.match(subject)
    if merge_match:
        pr_number = int(merge_match.group("pr"))

    conventional = CONVENTIONAL_RE.match(subject)
    commit_type = scope = None
    description = subject
    breaking = False

    if conventional:
        commit_type = conventional.group("type").lower()
        scope = (conventional.group("scope") or "").strip() or None
        description = conventional.group("desc").strip()
        breaking = bool(conventional.group("bang"))

    pr_match = PR_SUFFIX_RE.match(description)
    if pr_match:
        pr_number = int(pr_match.group("pr"))
        description = pr_match.group("desc").strip() or description

    note = _breaking_note(body)
    breaking = breaking or note is not None

    return Commit(
        sha=sha,
        short_sha=short_sha,
        subject=subject,
        body=body or "",
        author=author,
        date=date,
        type=commit_type,
        scope=scope,
        description=description,
        breaking=breaking,
        pr_number=pr_number,
        is_merge=is_merge,
        breaking_note=note,
    )
