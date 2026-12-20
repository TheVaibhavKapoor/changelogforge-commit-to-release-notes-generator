# PROGRESS — changelogforge builder shift, 2026-12-20

Branch: `feat/changelog-file-maintenance` (PR #2, open, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Phase 21 on PR #2: flags given an empty value are errors, not omissions.

The bug: `--release-version ""`, `--date ""`, `--repo-url ""` and
`--from ""` were tested for truthiness, so an explicitly supplied empty
value was treated as if the flag were absent. The tool silently fell back to
`--to`, today's date, the config `repo_url` or the newest tag and exited 0.

Now:

- `changelogforge/cli.py` — the `--unreleased` / `--changelog` option checks
  and the `--date` parser use `is not None`; `--from ""` goes to git (which
  refuses it) and `--release-version ""` goes to the heading validator.
- `changelogforge/config.py` — `repo_url_problem("")` reports an empty URL.
- `tests/test_cli.py` — 6 cases written first (all red: each exited 0).

Verification:

- `python3 -m pytest -o addopts="" -q` → 244 passed (238 before).
- Packed wheel in a fresh venv: `--help` 0; `--release-version ""` 2;
  `--date ""` 2; `--repo-url ""` 2; `--from ""` 2 for `generate` and
  `check`; `--to ""` 2; valid `--dry-run` and `--json` 0.

## Next

- Review findings on PR #2, or the next tag/ref edge from the plan (e.g.
  annotated tag objects, `--from` equal to a branch name).

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence; the repository still has none.
- Delete the untracked workspace scratch file `CL.md` (approval-gated).
- Post the shift comment on PR #2 if wanted.
