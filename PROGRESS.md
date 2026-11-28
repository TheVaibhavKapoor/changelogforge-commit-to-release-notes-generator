# PROGRESS

Handoff log for the changelogforge builder shifts.

## Done

- 2026-11-28: Phase 1 of `docs/PLAN.md` implemented on branch
  `feat/offline-changelog-cli` (PR open, not merged).
  - Test-first suite: 46 tests in `tests/` (parsing, real git repos, render,
    CLI, packaging metadata).
  - `changelogforge generate --from --to` with `--repo`, `--output`, `--json`,
    `--repo-url`, `--include-merges`; exit codes 0/1/2.
  - CI workflow `.github/workflows/ci.yml` (Python 3.10/3.12/3.13).
  - README rewritten from real command output; `docs/PLAN.md` and CHANGELOG added.
  - Proof: `python -m pytest` -> 42 passed; manual run on a temporary repo with
    tags v1.0.0..v1.1.0 produced grouped notes, JSON parsed, unknown tag exited 2,
    unwritable `--output` exited 1, not-a-repo exited 2.

## In progress

- Nothing mid-way; the branch is complete and waiting for review.

## Next

- Phase 2: `.changelogforge.toml` (section titles/order, ignored types,
  `repo_url`) and `changelogforge check --from --to` that exits 1 on
  non-conventional subjects. Test first; bad input cases included.
- Then Phase 3: `--changelog CHANGELOG.md` insertion that refuses duplicates.

## Decisions

- Python 3.10+, standard library only: a CI step with no dependency chain.
- Breaking commits appear only under "Breaking Changes" (listed once).
- `--from` excluded, `--to` included, matching `git log A..B`.
- Merge commits skipped by default; `--include-merges` keeps them.
- No AI/LLM pass and no paid API anywhere in the tool.

## Needs you

- Review and merge the pull request from `feat/offline-changelog-cli`
  (merging is the daily reviewer's job; the builder never merges).
