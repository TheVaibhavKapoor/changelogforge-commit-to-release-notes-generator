"""Inserting a rendered release into an existing CHANGELOG.md."""

from __future__ import annotations

import re

DEFAULT_TITLE = "# Changelog"

# An ATX heading may be indented by up to three spaces; four make it code.
_HEADING = re.compile(r"^ {0,3}##\s+(.+?)\s*$")
_H2 = re.compile(r"^ {0,3}##(?:\s|$)")
_ATX = re.compile(r"^ {0,3}#{1,6}(?:\s|$)")
_H1 = re.compile(r"^ {0,3}#(?:\s|$)")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


class ChangelogError(Exception):
    """Raised when a release cannot be inserted into the changelog."""


def normalize_version(text: str) -> str:
    """Compare versions without caring about brackets or a leading ``v``."""
    return text.strip().strip("[]").lstrip("vV").strip()


def heading_version(line: str) -> str | None:
    """The version a ``## `` release heading names, or ``None`` for another line.

    Covers the headings changelog generators write: ``## [1.1.0]``,
    ``## v1.1.0 - 2024-01-01``, ``## [1.1.0](compare-url) (2024-01-01)`` and
    ``## 1.1.0 (2024-01-01)``. The version is the bracketed text when the
    heading starts with a link, otherwise the first word up to a space,
    parenthesis or link, so a trailing date or compare link cannot hide it.
    """
    match = _HEADING.match(line)
    if not match:
        return None
    rest = match.group(1)
    if rest.startswith("["):
        end = rest.find("]")
        if end > 1:
            return rest[1:end].strip()
    token = re.split(r"[\s(\[]", rest, maxsplit=1)[0]
    return token.strip() or None


def _is_h2(line: str) -> bool:
    """True for a level-2 ATX heading, indented by up to three spaces."""
    return _H2.match(line) is not None


def _is_unreleased(line: str) -> bool:
    version = heading_version(line)
    return version is not None and normalize_version(version).lower() == "unreleased"


def _fenced_lines(lines: list[str]) -> set[int]:
    """Indexes of lines inside a fenced code block, the fence lines included.

    A changelog often shows the format it follows in a fence, and a ``## ``
    line in there is an example, not a release. Follows the CommonMark rule:
    a fence closes only on the same character, at least as long, with nothing
    but spaces after it; an unclosed fence runs to the end of the file.
    """
    fenced: set[int] = set()
    fence: str | None = None
    for index, line in enumerate(lines):
        match = _FENCE.match(line)
        if fence is None:
            if match:
                fence = match.group(1)
                fenced.add(index)
            continue
        fenced.add(index)
        if (
            match
            and match.group(1)[0] == fence[0]
            and len(match.group(1)) >= len(fence)
            and not line[match.end():].strip()
        ):
            fence = None
    return fenced


def _insert_index(lines: list[str]) -> int:
    """Index of the newest existing release heading, or just below the title.

    A leading ``## [Unreleased]`` section keeps its place at the top, so the
    new release goes after it rather than above it.
    """
    fenced = _fenced_lines(lines)
    for index, line in enumerate(lines):
        if index in fenced or not _is_h2(line):
            continue
        if not _is_unreleased(line):
            return index
        for later in range(index + 1, len(lines)):
            if later not in fenced and _is_h2(lines[later]):
                return later
        return len(lines)
    for index, line in enumerate(lines):
        if _H1.match(line):
            below = index + 1
            while below < len(lines) and not lines[below].strip():
                below += 1
            if below < len(lines) and below not in fenced and not _ATX.match(lines[below]):
                # The title's intro paragraph belongs with the title.
                while below < len(lines) and lines[below].strip() and below not in fenced:
                    below += 1
            return below
    return 0


def _section_span(lines: list[str], is_wanted) -> tuple[int, int] | None:
    """First ``## `` heading that ``is_wanted`` accepts, and where it ends.

    The section runs up to the next ``## `` heading or the end of the file,
    so a nested ``###`` subsection stays inside it.
    """
    fenced = _fenced_lines(lines)
    for index, line in enumerate(lines):
        if index in fenced or not _is_h2(line) or not is_wanted(line):
            continue
        for later in range(index + 1, len(lines)):
            if later not in fenced and _is_h2(lines[later]):
                return index, later
        return index, len(lines)
    return None


def _has_title(lines: list[str]) -> bool:
    """True when some line outside a fence is a level-1 heading."""
    fenced = _fenced_lines(lines)
    return any(_H1.match(line) for index, line in enumerate(lines) if index not in fenced)


def _with_title(lines: list[str]) -> list[str]:
    """Return ``lines`` with ``# Changelog`` above them when they have no title."""
    if not lines:
        return [DEFAULT_TITLE]
    if _has_title(lines):
        return lines
    return [DEFAULT_TITLE, "", *lines]


def set_unreleased(existing: str, *, body: str) -> str:
    """Return ``existing`` with the body of its Unreleased section replaced.

    Running it twice on the same history gives the same bytes, so the section
    can be refreshed on every build. The heading keeps whatever the file
    already calls it; a file without the section gets one above its newest
    release.
    """
    newline = "\r\n" if "\r\n" in existing else "\n"
    lines = existing.replace("\r\n", "\n").splitlines()

    section: list[str] = []
    if body.strip():
        section = body.replace("\r\n", "\n").strip("\n").split("\n")

    span = _section_span(lines, _is_unreleased)
    if span is None:
        index = _insert_index(lines)
        heading = "## [Unreleased]"
        before, after = lines[:index], lines[index:]
    else:
        index, end = span
        heading = lines[index].rstrip()
        before, after = lines[:index], lines[end:]

    while before and not before[-1].strip():
        before.pop()
    result = list(before)
    if result:
        result.append("")
    result.extend([heading, ""])
    if section:
        result.extend([*section, ""])
    tail = list(after)
    while tail and not tail[0].strip():
        tail.pop(0)
    result.extend(tail)
    while result and not result[-1].strip():
        result.pop()
    result = _with_title(result)

    text = "\n".join(result) + "\n"
    return text if newline == "\n" else text.replace("\n", "\r\n")


def insert_release(existing: str, *, version: str, date: str, body: str) -> str:
    """Return ``existing`` with a new release section above the older releases.

    Raises ``ChangelogError`` when the version already has a section, so a
    release is never listed twice.
    """
    newline = "\r\n" if "\r\n" in existing else "\n"
    lines = existing.replace("\r\n", "\n").splitlines()

    wanted = normalize_version(version).lower()
    fenced = _fenced_lines(lines)
    for index, line in enumerate(lines):
        if index in fenced:
            continue
        listed = heading_version(line)
        if listed is not None and normalize_version(listed).lower() == wanted:
            raise ChangelogError(
                f"version {listed} already has a section at line {index + 1}; "
                "remove it first to regenerate it"
            )

    section = [f"## [{version}] - {date}", ""]
    if body.strip():
        section.extend(body.replace("\r\n", "\n").strip("\n").split("\n"))
        section.append("")

    index = _insert_index(lines)
    head = lines[:index]
    while head and not head[-1].strip():
        head.pop()
    result = [*head, "", *section, *lines[index:]]
    while result and not result[0].strip():
        result.pop(0)
    while result and not result[-1].strip():
        result.pop()
    result = _with_title(result)

    text = "\n".join(result) + "\n"
    return text if newline == "\n" else text.replace("\n", "\r\n")
