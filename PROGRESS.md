# PROGRESS — changelogforge builder shift, 2026-12-24

Branch: `feat/changelog-file-maintenance` (PR #2, open, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Phase 25 on PR #2: `--to` refuses when more than one tag points at it.

The bug: with `v1.1.0` and `v1.1.1` on the same commit,
`generate --to v1.1.1` (no `--from`) silently picked one of the two tip tags
and then the tag before it (`v1.0.0`) as the starting point, so the notes for
`v1.1.1` repeated every change already released in `v1.1.0`, at exit 0. The
same happened for `--to HEAD` and for `check`.

Now:

- `changelogforge/gitread.py` — `previous_tag(repo, to_ref)` lists the tags
  at the commit `to_ref` resolves to; when there is more than one it raises
  `GitError("more than one tag points at '<to_ref>' (a, b); pass --from
  explicitly")`, before looking for the tag to use. The existing check for
  more than one tag at the *previous* release is unchanged.
- Tests first: `tests/test_gitread.py::test_two_tags_on_the_to_ref_are_ambiguous`
  and `tests/test_cli.py::test_ambiguous_tag_on_the_to_ref_exits_two`,
  `test_check_refuses_an_ambiguous_tag_on_the_to_ref`. All three failed
  before the fix (exit 0 / exit 1 instead of exit 2, no GitError raised).
- `README.md` — the `--from` default paragraph names tags on the `--to` ref.
- `CHANGELOG.md` — entry under Unreleased / Fixed.
- `docs/PLAN.md` — Phase 25 recorded.
- Commits: `4ced6bc` (code, tests, docs) and the commit adding this file.

## Checks (run on the final code, 2026-12-24)

- `python3 -m pytest -o addopts="" -q` in `/tmp/cfn`: 264 passed (261 before),
  exit 0.
- End-to-end in a fresh temp repo with `v1.1.0` and `v1.1.1` on the same
  commit: `generate --to v1.1.1` exited 2, stderr
  `changelogforge: more than one tag points at 'v1.1.1' (v1.1.0, v1.1.1); pass --from explicitly`,
  stdout empty; `generate --to v1.1.1 --from v1.0.0` exited 0 with the
  Features bullet.
- GitHub check runs on `4ced6bc`: `test (3.10)`, `test (3.12)`, `test (3.13)`
  all `completed success`.
- Workspace copies of the changed files synced with the branch.

## In progress

None.

## Next

- Wait for the daily reviewer's merge of PR #1, then PR #2 (builder never
  merges).
- Possible next small fix: an ambiguous bare name that is both a tag and a
  branch (git `rev-parse` warns and picks the tag while `git log a..b` may
  fail with a different message) — check first before building.

## Decisions

- Refusing on ambiguous tags at `--to` mirrors the existing refusal on
  ambiguous tags at the previous release; passing `--from` resolves both.
- The date used for the shift is 2026-12-24 UTC.

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence; the repository still has none.
- Delete the untracked workspace scratch file `CL.md` (approval-gated).
