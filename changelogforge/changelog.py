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
_SETEXT_UNDERLINE = re.compile(r"^ {0,3}(=+|-+)\s*$")
# A setext heading's text is a paragraph line, not a list item, quote, fence,
# rule, link reference definition or ATX heading.
_SETEXT_REJECT = re.compile(
    r"^(?:#{1,6}(?:\s|$)|`{3,}|~{3,}|>|[-+*](?:\s|$)|\d+[.)](?:\s|$)"
    r"|(?:[-*_]\s*){3,}|\[[^\]]+\]:)"
)


class ChangelogError(Exception):
    """Raised when a release cannot be inserted into the changelog."""


def normalize_version(text: str) -> str:
    """Compare versions without caring about brackets or a leading ``v``."""
    return text.strip().strip("[]").lstrip("vV").strip()


def _version_from_text(rest: str) -> str | None:
    """The version a heading's text names, or ``None`` for ordinary text."""
    if rest.startswith("["):
        end = rest.find("]")
        if end > 1:
            return rest[1:end].strip()
    token = re.split(r"[\s(\[]", rest, maxsplit=1)[0]
    return token.strip() or None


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
    return _version_from_text(match.group(1))


def _is_h2(line: str) -> bool:
    """True for a level-2 ATX heading, indented by up to three spaces."""
    return _H2.match(line) is not None


def _is_setext_text(text: str) -> bool:
    """True when a line can be the text of a setext heading."""
    stripped = text.lstrip(" \t")
    indent = text[: len(text) - len(stripped)]
    if not stripped or "\t" in indent or len(indent) > 3:
        return False
    return _SETEXT_REJECT.match(stripped) is None


def _setext_heading(
    lines: list[str], underline_index: int, fenced: set[int]
) -> tuple[int, int, str] | None:
    """The (level, first line, text) of a setext heading underlined here."""
    if underline_index in fenced:
        return None
    match = _SETEXT_UNDERLINE.match(lines[underline_index])
    if not match:
        return None
    start = underline_index - 1
    if start < 0 or start in fenced or not _is_setext_text(lines[start]):
        return None
    while (
        start > 0
        and start - 1 not in fenced
        and _is_setext_text(lines[start - 1])
    ):
        start -= 1
    level = 1 if match.group(1)[0] == "=" else 2
    return level, start, lines[start]


def _h2_headings(lines: list[str], fenced: set[int]) -> list[tuple[int, str, int]]:
    """(first line index, heading content, line count) for every level-2 heading."""
    headings: list[tuple[int, str, int]] = []
    for index, line in enumerate(lines):
        if index in fenced:
            continue
        if _is_h2(line):
            headings.append((index, line, 1))
            continue
        setext = _setext_heading(lines, index, fenced)
        if setext is not None and setext[0] == 2:
            start, text = setext[1], setext[2]
            headings.append((start, text, index - start + 1))
    return headings


def _heading_version(heading: str) -> str | None:
    """Version named by an ATX or setext heading's line."""
    if _HEADING.match(heading):
        return heading_version(heading)
    if _is_h2(heading):
        return None
    return _version_from_text(heading.strip())


def _is_unreleased(version: str) -> bool:
    return normalize_version(version).lower() == "unreleased"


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
    headings = _h2_headings(lines, fenced)
    for position, (index, heading, _) in enumerate(headings):
        version = _heading_version(heading)
        if version is None or not _is_unreleased(version):
            return index
        if position + 1 < len(headings):
            return headings[position + 1][0]
        return len(lines)
    for index, line in enumerate(lines):
        if index in fenced:
            continue
        setext = _setext_heading(lines, index, fenced)
        title_ends = index + 1 if _H1.match(line) else None
        if setext is not None and setext[0] == 1:
            title_ends = index + 1
        if title_ends is None:
            continue
        below = title_ends
        while below < len(lines) and not lines[below].strip():
            below += 1
        if below < len(lines) and below not in fenced and not _ATX.match(lines[below]):
            # The title's intro paragraph belongs with the title.
            while below < len(lines) and lines[below].strip() and below not in fenced:
                if _ATX.match(lines[below]) or _setext_heading(lines, below, fenced):
                    break
                below += 1
        return below
    return 0


def _section_span(lines: list[str], is_wanted) -> tuple[int, int, int] | None:
    """First heading that ``is_wanted`` accepts, its end and heading line count.

    The section runs up to the next level-2 heading or the end of the file,
    so a nested ``###`` subsection stays inside it.
    """
    fenced = _fenced_lines(lines)
    headings = _h2_headings(lines, fenced)
    for position, (index, heading, count) in enumerate(headings):
        version = _heading_version(heading)
        if version is None or not is_wanted(version):
            continue
        if position + 1 < len(headings):
            return index, headings[position + 1][0], count
        return index, len(lines), count
    return None


def _has_title(lines: list[str]) -> bool:
    """True when some line outside a fence is a level-1 heading."""
    fenced = _fenced_lines(lines)
    if any(_H1.match(line) for index, line in enumerate(lines) if index not in fenced):
        return True
    return any(
        (setext := _setext_heading(lines, index, fenced)) is not None
        and setext[0] == 1
        for index in range(len(lines))
    )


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
        index, end, count = span
        heading = "\n".join(part.rstrip() for part in lines[index : index + count])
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
    for index, heading, _ in _h2_headings(lines, fenced):
        listed = _heading_version(heading)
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
