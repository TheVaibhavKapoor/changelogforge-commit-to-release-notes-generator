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


def group_commits(commits: Iterable[Commit]) -> list[tuple[str, list[Commit]]]:
    """Group commits into titled sections, dropping empty ones.

    Breaking commits appear only under "Breaking Changes" so a release
    reader cannot miss them and each change is listed once.
    """
    buckets: dict[str, list[Commit]] = {BREAKING_TITLE: []}
    for _, title in TYPE_SECTIONS:
        buckets[title] = []
    buckets[OTHER_TITLE] = []

    titles = {name: title for name, title in TYPE_SECTIONS}
    for commit in commits:
        if commit.breaking:
            buckets[BREAKING_TITLE].append(commit)
        elif commit.type in titles:
            buckets[titles[commit.type]].append(commit)
        else:
            buckets[OTHER_TITLE].append(commit)

    ordered = [BREAKING_TITLE, *(title for _, title in TYPE_SECTIONS), OTHER_TITLE]
    return [(title, buckets[title]) for title in ordered if buckets[title]]


def _markdown_entry(commit: Commit, repo_url: str | None) -> str:
    label = f"**{commit.scope}**: " if commit.scope else ""
    line = f"- {label}{commit.description}"
    if commit.pr_number is not None:
        line += f" (#{commit.pr_number})"
    if repo_url:
        line += f" ([{commit.short_sha}]({repo_url.rstrip('/')}/commit/{commit.sha}))"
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
) -> str:
    commits = list(commits)
    lines = [f"# Release notes: {to_ref}", ""]
    if not commits:
        lines.append(f"No changes between `{from_ref}` and `{to_ref}`.")
        return "\n".join(lines) + "\n"

    for title, entries in group_commits(commits):
        lines.extend([f"## {title}", ""])
        lines.extend(_markdown_entry(commit, repo_url) for commit in entries)
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def render_json(
    commits: Iterable[Commit],
    *,
    from_ref: str,
    to_ref: str,
) -> dict[str, Any]:
    commits = list(commits)
    return {
        "from": from_ref,
        "to": to_ref,
        "commit_count": len(commits),
        "sections": [
            {"title": title, "entries": [_entry(commit) for commit in entries]}
            for title, entries in group_commits(commits)
        ],
    }
