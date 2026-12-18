# PROGRESS — changelogforge builder shift, 2026-12-18

Branch: `feat/changelog-file-maintenance` (PR #2, open, mergeable, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Phase 19 on PR #2: `--to` commit ids vs hex-named tags.

The bug: `generate --from v1.0.0 --to <5-char sha> --changelog CH.md` exited 0
and wrote `## [abc12] - 2026-02-03` — a commit id used as the version label —
because `_looks_like_commit_id()` required 7+ hex digits. Meanwhile a real tag
named `abcdef0` (7 hex digits) was refused with the "needs
--release-version" error.

Now:

- `changelogforge/gitread.py` — new `is_tag(repo, ref)` checks
  `refs/tags/<ref>` via `git rev-parse --verify --quiet`.
- `changelogforge/cli.py` — `_looks_like_commit_id()` matches 4–40 hex
  digits (git resolves abbreviations from 4), and the `--release-version`
  requirement applies only when the ref is not an existing tag.
- `tests/test_cli.py` — 3 cases added first: 5-char SHA exits 2 naming
  `--release-version` with the changelog byte-identical (red: exited 0);
  hex tags `abcd` (4) and `abcdef0` (7) accepted as heading versions (the
  7-char case red: exited 2; the 4-char case a guard green before/after).
- `tests/test_gitread.py` — 2 tests for `is_tag` (tag true; HEAD, SHA and
  missing name false).
- `README.md`, `CHANGELOG.md`, `docs/PLAN.md` Phase 19, `PROGRESS.md`.

## Checks

- `python3 -m pytest -o addopts="" -q` → 235 passed (230 before).
- `python3 -m py_compile` on changed modules/tests → 0.
- Packed wheel in a fresh venv: `changelogforge --help` 0; 5-char `--to` with
  `--changelog` exits 2 with `--to is a commit id or HEAD, so the release
  heading needs --release-version`; tag `abcd` exits 0 writing
  `## [abcd] - 2026-02-03`.
- CI on the pushed head: see PR #2.

## Next

- A one-line commit `BREAKING CHANGE: ...` with no blank line is rendered as
  Other Changes, not Breaking Changes (decide and document).
- Review findings on PR #2, if any arrive.

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence; the repository still has none.
- Delete the untracked workspace scratch file `CL.md` (approval-gated).
- Post the shift comment on PR #2 if wanted.
