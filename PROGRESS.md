# PROGRESS — changelogforge builder shift, 2026-12-23

Branch: `feat/changelog-file-maintenance` (PR #2, open, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Phase 24 on PR #2: remote-tracking ref spellings write the bare branch name.

The bug: `generate --from v1.0.0 --to origin/main --changelog CH.md` wrote
`## [origin/main] - DATE`, and `--to refs/remotes/origin/release/2.0` wrote
`## [refs/remotes/origin/release/2.0] - DATE`, at exit 0, even though both
name a real remote-tracking branch.

Now:

- `changelogforge/gitread.py` — `ref_label(repo, ref)` also resolves
  `origin/main`, `refs/remotes/origin/main`, `remotes/origin/main` and
  peeled forms (`origin/main^{}`, `refs/remotes/origin/main^{commit}`) to the
  branch part after the remote name (`main`, `release/2.0`). New helper
  `_remote_branch()` checks `refs/remotes/<remote>/<branch>` with
  `show-ref --verify`; a remote `HEAD`, a missing ref or a bare name with no
  slash returns None. Tags and local branches still win over a remote ref
  of the same spelling, as in `git rev-parse`.
- `changelogforge/cli.py` — unchanged; it already uses `ref_label()` for the
  changelog heading version.
- Tests first: 2 in `tests/test_gitread.py` and 2 in `tests/test_cli.py`
  (remote-tracking spellings, missing and `HEAD` remotes; CLI headings for
  `origin/main` and `refs/remotes/origin/release/2.0`). The gitread test was
  red before the change (`ref_label(..., "origin/main")` returned None).
- `README.md`, `CHANGELOG.md`, `docs/PLAN.md` (Phase 24) updated.

## In progress

Nothing.

## Next

- Review findings on PR #2, or remote-tracking refs given with a peeled
  `refs/remotes/...^{commit}` (already covered) — next candidates: `--to`
  with an ambiguous short ref, or docs polish.

## Decisions

- Remote-tracking heading version is the branch part (`origin/release/2.0`
  → `release/2.0`), consistent with `refs/heads/release/2.0` → `release/2.0`.
- A remote `HEAD` (`refs/remotes/origin/HEAD`) is not a branch name and
  yields None.

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence; the repository still has none.
- Delete the untracked workspace scratch file `CL.md` (approval-gated).
