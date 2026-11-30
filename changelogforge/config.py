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

from .render import OTHER_TITLE, TYPE_SECTIONS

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
    for name, title in raw.items():
        if not isinstance(title, str) or not title.strip():
            raise ConfigError(f"{path}: section title for {name!r} must be a non-empty string")
        sections.append((name.strip(), title.strip()))
    return tuple(sections) or TYPE_SECTIONS


def _ignore(raw: object, path: Path) -> frozenset[str]:
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise ConfigError(f"{path}: ignore must be a list of commit type strings")
    return frozenset(item.strip() for item in raw if item.strip())


def load_config(repo: Path, explicit: Path | None = None) -> Config:
    """Load the config for ``repo``, or return defaults when there is none.

    An explicit path must exist. Without one, ``.changelogforge.toml`` in the
    repository root is used when present, otherwise the built-in defaults.
    """
    path = explicit if explicit is not None else repo / CONFIG_FILENAME
    if not path.is_file():
        if explicit is not None:
            raise ConfigError(f"config file not found: {path}")
        return Config()

    _require_toml_reader(path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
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

    other_title = data.get("other_title", OTHER_TITLE)
    if not isinstance(other_title, str) or not other_title.strip():
        raise ConfigError(f"{path}: other_title must be a non-empty string")

    return Config(
        sections=_sections(data["sections"], path) if "sections" in data else TYPE_SECTIONS,
        ignore=_ignore(data["ignore"], path) if "ignore" in data else frozenset(),
        other_title=other_title.strip(),
        repo_url=repo_url.strip() if repo_url else None,
        source=str(path),
    )
