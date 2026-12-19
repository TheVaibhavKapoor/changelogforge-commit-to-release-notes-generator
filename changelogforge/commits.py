"""Parsing of a single commit subject/body into release-note facts."""

from __future__ import annotations

import re
from dataclasses import dataclass

CONVENTIONAL_RE = re.compile(
    r"^(?P<type>[A-Za-z][A-Za-z0-9_-]*)(?:\((?P<scope>[^()]+)\))?(?P<bang>!)?:\s+(?P<desc>.+)$"
)
PR_SUFFIX_RE = re.compile(r"^(?P<desc>.*?)\s*\(#(?P<pr>\d+)\)$")
MERGE_PR_RE = re.compile(r"^Merge pull request #(?P<pr>\d+)\b")
BREAKING_FOOTER_RE = re.compile(r"^BREAKING[ -]CHANGE:[ \t]*(?P<note>.*)$", re.IGNORECASE)
FOOTER_TOKEN_RE = re.compile(r"^[A-Za-z][A-Za-z-]*(?::[ \t]| #)")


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
    """The BREAKING CHANGE note, with its wrapped lines kept.

    The note runs to the next commit-footer token (``Refs: #12``) or a blank
    line, so a wrapped note is not cut off after its first line.
    """
    lines = (body or "").splitlines()
    for index, line in enumerate(lines):
        match = BREAKING_FOOTER_RE.match(line)
        if not match:
            continue
        parts = [match.group("note").strip()]
        for follow in lines[index + 1 :]:
            text = follow.strip()
            if not text or FOOTER_TOKEN_RE.match(text):
                break
            parts.append(text)
        note = " ".join(part for part in parts if part)
        return note or None
    return None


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
    subject_footer_only = False
    subject = (subject or "").strip().splitlines()[0].strip() if (subject or "").strip() else ""
    if not subject:
        raise ValueError("commit subject must not be empty")

    pr_number = None
    merge_match = MERGE_PR_RE.match(subject)
    if merge_match:
        pr_number = int(merge_match.group("pr"))

    conventional = CONVENTIONAL_RE.match(subject)
    if conventional and BREAKING_FOOTER_RE.match(subject):
        # `BREAKING-CHANGE: ...` also matches the conventional pattern (the
        # type may contain hyphens); the explicit footer wins.
        conventional = None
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
    if note is None and conventional is None:
        # A footer-only message (``BREAKING CHANGE: ...`` as the whole commit
        # message, no body) has no `type:` subject; the note becomes the
        # description instead of repeating the footer token as both text and
        # sub-note.
        subject_note = _breaking_note(subject)
        if subject_note is not None:
            note = subject_note
            description = subject_note
            subject_footer_only = True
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
        breaking_note=None if subject_footer_only else note,
    )
