"""Reading ``.changelogforge.toml``: section titles, ignored types, repo URL."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any


def _toml_reader() -> Any:
    """The stdlib TOML reader, the tomli backport, or None on 3.10 without it."""
    for name in ("tomllib", "tomli"):
        try:
            return import_module(name)
        except ModuleNotFoundError:
            continue
    return None


tomllib = _toml_reader()

from .render import BREAKING_TITLE, OTHER_TITLE, TYPE_SECTIONS

CONFIG_FILENAME = ".changelogforge.toml"
ALLOWED_KEYS = {"sections", "ignore", "repo_url", "other_title"}


class ConfigError(Exception):
    """Raised when a config file is unreadable or invalid."""


@dataclass(frozen=True)
class Config:
    sections: tuple[tuple[str, str], ...] = TYPE_SECTIONS
    ignore: frozenset[str] = frozenset()
    other_title: str = OTHER_TITLE
    repo_url: str | None = None
    source: str | None = None

    @property
    def known_types(self) -> set[str]:
        return {name for name, _ in self.sections} | set(self.ignore)


def _control_characters(text: str) -> list[str]:
    """Control and line-separator characters in ``text``, without repeats."""
    return sorted(
        {ch for ch in text if ord(ch) < 0x20 or ord(ch) == 0x7F or ch in "\x85\u2028\u2029"}
    )


def _found(characters: list[str]) -> str:
    return ", ".join(repr(ch) for ch in characters)


def title_problem(value: str) -> str | None:
    """Why ``value`` cannot be a heading title, or ``None`` when it can.

    A line break inside a title starts a heading of its own, so a config file
    could plant a release section for a version that was never released.
    """
    found = _control_characters(value)
    if found:
        return f"must be one line without control characters, got {_found(found)}"
    return None


def repo_url_problem(value: str) -> str | None:
    """Why ``value`` cannot be the commit link base, or ``None`` when it can."""
    if not value:
        return "must be a non-empty URL, got an empty value"
    found = _control_characters(value)
    if found:
        return f"must be one URL without line breaks, got {_found(found)}"
    if any(ch.isspace() for ch in value):
        return f"must not contain spaces, got {value!r}"
    return None


def _require_toml_reader(path: Path) -> None:
    if tomllib is None:  # pragma: no cover - only on 3.10 without tomli
        raise ConfigError(
            f"reading {path} needs Python 3.11+ or the tomli package; "
            "install changelogforge[dev] or use --repo-url instead"
        )


def _sections(raw: object, path: Path) -> tuple[tuple[str, str], ...]:
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: [sections] must be a table of type = \"Title\" entries")
    sections: list[tuple[str, str]] = []
    by_type: dict[str, str] = {}
    by_title: dict[str, str] = {}
    for name, title in raw.items():
        if not isinstance(title, str) or not title.strip():
            raise ConfigError(f"{path}: section title for {name!r} must be a non-empty string")
        commit_type = name.strip().lower()
        if not commit_type:
            raise ConfigError(f"{path}: [sections] has an entry with a blank commit type")
        title = title.strip()
        problem = title_problem(title)
        if problem:
            raise ConfigError(f"{path}: section title for {commit_type!r} {problem}")
        if commit_type in by_type:
            raise ConfigError(
                f"{path}: commit type {commit_type!r} is listed twice "
                f"(once as {by_type[commit_type]!r}); give each type a single title"
            )
        if title == BREAKING_TITLE:
            raise ConfigError(
                f"{path}: {title!r} is written by changelogforge itself for breaking "
                f"commits; rename the {commit_type!r} section"
            )
        if title in by_title:
            raise ConfigError(
                f"{path}: commit types {by_title[title]!r} and {commit_type!r} share "
                f"the title {title!r}; their commits would be merged into one section. "
                "Give each type its own title"
            )
        by_type[commit_type] = title
        by_title[title] = commit_type
        sections.append((commit_type, title))
    return tuple(sections) or TYPE_SECTIONS


def _ignore(raw: object, path: Path) -> frozenset[str]:
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise ConfigError(f"{path}: ignore must be a list of commit type strings")
    types: set[str] = set()
    for item in raw:
        commit_type = item.strip().lower()
        if not commit_type:
            raise ConfigError(
                f"{path}: ignore has a blank commit type; list the type to skip, "
                'for example ignore = ["chore"]'
            )
        types.add(commit_type)
    return frozenset(types)


def load_config(repo: Path, explicit: Path | None = None) -> Config:
    """Load the config for ``repo``, or return defaults when there is none.

    An explicit path must exist. Without one, ``.changelogforge.toml`` in the
    repository root is used when present, otherwise the built-in defaults.
    """
    path = explicit if explicit is not None else repo / CONFIG_FILENAME
    if path.is_dir():
        raise ConfigError(
            f"config file {path} is a directory; point --config at a TOML file "
            "or remove the directory"
        )
    if not path.is_file():
        if explicit is not None:
            raise ConfigError(f"config file not found: {path}")
        return Config()

    _require_toml_reader(path)
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ConfigError(
            f"{path}: is not valid UTF-8 ({exc.reason} at byte {exc.start}); "
            "save it as UTF-8 and retry"
        ) from exc
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: invalid TOML: {exc}") from exc

    unknown = sorted(set(data) - ALLOWED_KEYS)
    if unknown:
        raise ConfigError(
            f"{path}: unknown key(s) {', '.join(unknown)}; allowed: {', '.join(sorted(ALLOWED_KEYS))}"
        )

    repo_url = data.get("repo_url")
    if repo_url is not None and (not isinstance(repo_url, str) or not repo_url.strip()):
        raise ConfigError(f"{path}: repo_url must be a non-empty string")
    if repo_url is not None:
        problem = repo_url_problem(repo_url.strip())
        if problem:
            raise ConfigError(f"{path}: repo_url {problem}")

    other_title = data.get("other_title", OTHER_TITLE)
    if not isinstance(other_title, str) or not other_title.strip():
        raise ConfigError(f"{path}: other_title must be a non-empty string")
    other_title = other_title.strip()
    problem = title_problem(other_title)
    if problem:
        raise ConfigError(f"{path}: other_title {problem}")
    if other_title == BREAKING_TITLE:
        raise ConfigError(
            f"{path}: {other_title!r} is written by changelogforge itself; "
            "pick another title for other_title"
        )

    sections = _sections(data["sections"], path) if "sections" in data else TYPE_SECTIONS
    if other_title in {title for _, title in sections}:
        raise ConfigError(
            f"{path}: other_title {other_title!r} is also a section title; "
            "untyped commits would be merged into that section. Pick another title"
        )

    return Config(
        sections=sections,
        ignore=_ignore(data["ignore"], path) if "ignore" in data else frozenset(),
        other_title=other_title,
        repo_url=repo_url.strip() if repo_url else None,
        source=str(path),
    )
