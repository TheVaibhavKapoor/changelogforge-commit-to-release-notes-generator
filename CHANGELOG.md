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
- `generate --changelog CHANGELOG.md` inserts the release above the older ones,
  refuses a version that is already listed, and supports `--release-version`,
  `--date` and `--dry-run`.
- `--from` is optional: the newest tag before `--to` is used, and an ambiguous
  or missing tag exits 2 with the tag names instead of guessing.
- A leading `## [Unreleased]` section keeps its place at the top; the new
  release is inserted after it.
- `--to` defaults to `HEAD`, so `changelogforge generate` alone writes the
  notes for everything since the newest tag.
- `changelogforge check --json` prints the problems as one JSON document on
  stdout with nothing on stderr, and keeps the 1/0 exit codes.
- `generate --changelog FILE --unreleased` rewrites the body of the
  `[Unreleased]` section from the newest tag to `--to`, adding the section when
  the file has none; a second run leaves the file byte-identical, and a range
  with nothing to report leaves the file alone.

### Fixed

- A `\x1f` inside a commit subject no longer truncates the subject and pushes
  the remaining fields out of place; the whole message is read as one field and
  split into subject and body after cleaning. A control character between two
  words now reads as a space instead of joining them.

### Fixed

- A commit message containing a field or record separator (`\x1f`, NUL) no
  longer aborts the run: control characters are stripped from the subject and
  body, and only the body is split off with the remaining separator.
