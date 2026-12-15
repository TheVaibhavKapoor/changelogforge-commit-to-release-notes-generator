"""Rendering parsed commits as markdown release notes or JSON."""

from __future__ import annotations

from typing import Any, Iterable

from .commits import Commit

BREAKING_TITLE = "Breaking Changes"

TYPE_SECTIONS: tuple[tuple[str, str], ...] = (
    ("feat", "Features"),
    ("fix", "Bug Fixes"),
    ("perf", "Performance"),
    ("docs", "Documentation"),
    ("refactor", "Refactoring"),
    ("test", "Tests"),
    ("build", "Build"),
    ("ci", "CI"),
    ("chore", "Chores"),
    ("revert", "Reverts"),
)
OTHER_TITLE = "Other Changes"
KNOWN_TYPES = {name for name, _ in TYPE_SECTIONS}


def _entry(commit: Commit) -> dict[str, Any]:
    return {
        "type": commit.type,
        "scope": commit.scope,
        "description": commit.description,
        "breaking": commit.breaking,
        "sha": commit.sha,
        "short_sha": commit.short_sha,
        "pr": commit.pr_number,
        "author": commit.author,
        "breaking_note": commit.breaking_note,
    }


def group_commits(
    commits: Iterable[Commit],
    *,
    sections: tuple[tuple[str, str], ...] = TYPE_SECTIONS,
    ignore: frozenset[str] | set[str] = frozenset(),
    other_title: str = OTHER_TITLE,
) -> list[tuple[str, list[Commit]]]:
    """Group commits into titled sections, dropping empty ones.

    Breaking commits appear only under "Breaking Changes" so a release
    reader cannot miss them and each change is listed once; a breaking
    commit of an ignored type is therefore still shown.
    """
    buckets: dict[str, list[Commit]] = {BREAKING_TITLE: []}
    for _, title in sections:
        buckets[title] = []
    buckets[other_title] = []

    titles = {name: title for name, title in sections}
    for commit in commits:
        if commit.breaking:
            buckets[BREAKING_TITLE].append(commit)
        elif commit.type in ignore:
            continue
        elif commit.type in titles:
            buckets[titles[commit.type]].append(commit)
        else:
            buckets[other_title].append(commit)

    ordered = [BREAKING_TITLE, *(title for _, title in sections), other_title]
    seen: set[str] = set()
    result = []
    for title in ordered:
        if title in seen or not buckets[title]:
            continue
        seen.add(title)
        result.append((title, buckets[title]))
    return result


# Characters a bare markdown link destination cannot carry safely. A `)` ends
# the destination at that point, so the rest of the URL and the closing paren
# land in the changelog as text; `<`, `>`, `[`, `]` and `\` are not legal in a
# bare destination either. Percent-encoding reads the same on the server.
_DESTINATION_ESCAPES = {
    "(": "%28",
    ")": "%29",
    "[": "%5B",
    "]": "%5D",
    "<": "%3C",
    ">": "%3E",
    "\\": "%5C",
}


def _link_destination(url: str) -> str:
    return "".join(_DESTINATION_ESCAPES.get(character, character) for character in url)


def _markdown_entry(commit: Commit, repo_url: str | None) -> str:
    label = f"**{commit.scope}**: " if commit.scope else ""
    line = f"- {label}{commit.description}"
    if commit.pr_number is not None:
        line += f" (#{commit.pr_number})"
    if repo_url:
        destination = f"{repo_url.rstrip('/')}/commit/{commit.sha}"
        line += f" ([{commit.short_sha}]({_link_destination(destination)}))"
    else:
        line += f" ({commit.short_sha})"
    if commit.breaking and commit.breaking_note:
        line += f"\n  - {commit.breaking_note}"
    return line


def render_markdown(
    commits: Iterable[Commit],
    *,
    from_ref: str,
    to_ref: str,
    repo_url: str | None = None,
    sections: tuple[tuple[str, str], ...] = TYPE_SECTIONS,
    ignore: frozenset[str] | set[str] = frozenset(),
    other_title: str = OTHER_TITLE,
) -> str:
    commits = list(commits)
    lines = [f"# Release notes: {to_ref}", ""]
    if not commits:
        lines.append(f"No changes between `{from_ref}` and `{to_ref}`.")
        return "\n".join(lines) + "\n"

    body = render_release_body(
        commits, repo_url=repo_url, sections=sections, ignore=ignore, other_title=other_title
    )
    if not body:
        lines.append(f"No user-facing changes between `{from_ref}` and `{to_ref}`.")
        return "\n".join(lines) + "\n"

    lines.append(body.rstrip("\n"))
    return "\n".join(lines) + "\n"


def render_release_body(
    commits: Iterable[Commit],
    *,
    repo_url: str | None = None,
    sections: tuple[tuple[str, str], ...] = TYPE_SECTIONS,
    ignore: frozenset[str] | set[str] = frozenset(),
    other_title: str = OTHER_TITLE,
    heading_level: int = 2,
) -> str:
    """Sections and entries only, for a release heading the caller writes.

    ``heading_level`` is raised when the body sits under its own release
    heading, so the document keeps a single level-two outline.
    Returns an empty string when the range has no user-facing changes.
    """
    grouped = group_commits(commits, sections=sections, ignore=ignore, other_title=other_title)
    marker = "#" * heading_level
    lines: list[str] = []
    for title, entries in grouped:
        lines.extend([f"{marker} {title}", ""])
        lines.extend(_markdown_entry(commit, repo_url) for commit in entries)
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n" if lines else ""


def render_json(
    commits: Iterable[Commit],
    *,
    from_ref: str,
    to_ref: str,
    sections: tuple[tuple[str, str], ...] = TYPE_SECTIONS,
    ignore: frozenset[str] | set[str] = frozenset(),
    other_title: str = OTHER_TITLE,
) -> dict[str, Any]:
    commits = list(commits)
    return {
        "from": from_ref,
        "to": to_ref,
        "commit_count": len(commits),
        "sections": [
            {"title": title, "entries": [_entry(commit) for commit in entries]}
            for title, entries in group_commits(
                commits, sections=sections, ignore=ignore, other_title=other_title
            )
        ],
    }
