# PROGRESS — changelogforge builder shift, 2026-12-25

Branch: `feat/changelog-file-maintenance` (PR #2, open, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

- Pushed the 2026-12-24 PROGRESS.md update that was left uncommitted
  (`e9b9748`).
- Phase 26 on PR #2: explicit empty path flags are refused.

The bug: `generate --changelog ""` and `--output ""` printed the notes to
stdout at exit 0, `--config ""` silently skipped the config file, and
`--repo ""` silently resolved to the current directory (a git error there
could even look unrelated), all at exit 0.

Now:

- `changelogforge/cli.py` — `_empty_path_problem(args)` checks `--repo`,
  `--config`, `--output` and `--changelog` for an explicit empty value and
  returns `"<flag> needs <what>, got an empty value"`; `_generate` and
  `_check` exit 2 with it (stdout empty).
- Tests first: 5 in `tests/test_cli.py` — `test_empty_changelog_path_is_refused`,
  `test_empty_output_path_is_refused`, `test_empty_config_path_is_refused`,
  `test_empty_repo_path_is_refused`, `test_check_refuses_an_empty_config_path`.
  All failed before the fix (exit 0, or exit 1 from a git error for `--repo`).
- `README.md`, `CHANGELOG.md`, `docs/PLAN.md` (Phase 26) updated.
- Commits on `feat/changelog-file-maintenance`: `e9b9748` (prior shift's
  PROGRESS.md), `5f35129` (code, tests, docs), then the commit adding this file.

## Checks (run on the final code, 2026-12-25)

- `python3 -m pytest -o addopts="" -q` in `/tmp/cfn`: 269 passed (264 before),
  exit 0.
- End-to-end in a fresh temp repo: each of `--changelog ""`, `--output ""`,
  `--config ""`, `--repo ""` exited 2 with the flag named, stdout empty;
  `check --config ""` exited 2; `--help` and a normal `generate` exited 0.
- Workspace copies of the changed files synced with the branch.

## In progress

None.

## Next

- Wait for the daily reviewer's merge of PR #1, then PR #2 (builder never
  merges).
- Possible next small fix: an ambiguous bare name that is both a tag and a
  branch. Checked this shift: `git rev-parse` and `git log a..b` both warn on
  stderr and pick the tag, so the tool already matches git; nothing to fix
  unless the warning should be surfaced.
- Other candidates: whitespace-only path options (`--changelog " "`), or
  checking that a write to `--output`/`--changelog` refuses a directory
  path before doing git work.

## Decisions

- Explicit empty path flags are refused uniformly across `generate` and
  `check`, matching the Phase 21 rule for empty string options.
- The date used for the shift is 2026-12-25 UTC.

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence; the repository still has none.
- Delete the untracked workspace scratch file `CL.md` (approval-gated).
