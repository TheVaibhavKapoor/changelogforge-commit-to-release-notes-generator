# Changelog

## [Unreleased]

### Added

- `changelogforge generate --from REF --to REF` reads a local git range and
  writes release notes as markdown or JSON, offline.
- Conventional Commit parsing: type, scope, `!` and `BREAKING CHANGE:` footers,
  trailing `(#PR)` markers.
- Grouped sections with breaking changes listed once at the top.
- `--repo`, `--output`, `--json`, `--repo-url` and `--include-merges` options;
  exit codes 0/1/2 and errors on stderr.
- GitHub Actions workflow running pytest on Python 3.10, 3.12 and 3.13.
- `.changelogforge.toml` (or `--config FILE`) sets section titles and order,
  `ignore`d commit types, `other_title` and `repo_url`; `--repo-url` wins.
- `changelogforge check --from --to` lists commits that are not a Conventional
  Commit of a configured type and exits 1; a clean range exits 0.

### Fixed

- A commit message containing a field or record separator (`\x1f`, NUL) no
  longer aborts the run: control characters are stripped from the subject and
  body, and only the body is split off with the remaining separator.
