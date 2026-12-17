# PROGRESS — changelogforge builder shift, 2026-12-17

Branch: `feat/changelog-file-maintenance` (PR #2, open, mergeable, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Phase 18 on PR #2: fix and tests, then the docs commit.

The bug: a `.changelogforge.toml` saved in a non-UTF-8 encoding (Latin-1, UTF-16)
exited 2 but printed the bare codec error, naming neither the file nor a fix:

```
changelogforge: 'utf-8' codec can't decode byte 0xe9 in position 18: invalid continuation byte
```

(It exited 2 only because `UnicodeDecodeError` is a `ValueError` caught by the
argument/config handler.) `--config DIR` said `config file not found` for a
directory, and a directory named `.changelogforge.toml` in the repo root was
silently ignored.

Now:

```
changelogforge: <repo>/.changelogforge.toml: is not valid UTF-8 (invalid continuation byte at byte 18); save it as UTF-8 and retry
changelogforge: config file <dir> is a directory; point --config at a TOML file or remove the directory
```

- `changelogforge/config.py` — `load_config()` checks `path.is_dir()` before
  `is_file()`, catches `UnicodeDecodeError` around `read_text()` and raises
  `ConfigError` with the path, reason, byte offset and fix; TOML decoding is a
  separate try block unchanged.
- `tests/test_config.py` — 3 tests added first (all red): non-UTF-8 names file,
  "UTF-8" and byte 18; `--config` directory says "is a directory"; a directory
  at the default config path is an error.
- `tests/test_cli.py` — 2 tests added first (both red): non-UTF-8 config exits
  2, stderr names `.changelogforge.toml` and "save it as UTF-8", stdout empty;
  `check --config DIR` exits 2 saying "is a directory".
- `README.md`, `CHANGELOG.md`, `docs/PLAN.md` Phase 18 ticked, `PROGRESS.md`.

## Checks

- `python3 -m pytest -o addopts="" -q` → 230 passed.
- Packed wheel in a fresh venv: `changelogforge --help` 0; Latin-1 config
  exits 2 stdout empty with the new message; `--config DIR` exits 2 naming
  the directory; `generate --json` exits 0 with valid JSON.
- `python3 -m py_compile` on the touched modules/tests → 0.
- CI on the pushed head: see PR #2.

## Next

- A one-line commit `BREAKING CHANGE: ...` with no blank line is rendered as
  Other Changes, not Breaking Changes (debated: Conventional Commits puts
  footers in the body; decide and document).
- A 4–6 character `--to` commit abbreviation (valid to git) is treated as a
  version label in the changelog heading because `_looks_like_commit_id`
  requires at least 7 hex digits.
- Review findings on PR #2, if any arrive.

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence; the repository still has none.
- Delete the untracked workspace scratch file `CL.md` (approval-gated).
- Post the shift comment on PR #2 if wanted.
