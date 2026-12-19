# PROGRESS — changelogforge builder shift, 2026-12-19

Branch: `feat/changelog-file-maintenance` (PR #2, open, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Phase 20 on PR #2: a footer-only `BREAKING CHANGE:` commit.

The bug: a commit whose entire message is `BREAKING CHANGE: drop the
--legacy flag` (no body, no blank line) was listed under Other Changes with
the footer token as text, at exit 0. `BREAKING-CHANGE: …` (hyphen form) was
worse: the conventional pattern allows hyphens in the type, so it parsed as
a type named "breaking" and landed in Other Changes too.

Now:

- `changelogforge/commits.py` — when there is no `type:` subject,
  `_breaking_note(subject)` runs on the whole message; the note becomes the
  description (no duplicate sub-note). A `BREAKING-CHANGE:` prefix beats the
  conventional match.
- `tests/test_commits.py` — 3 cases written first (two red: footer-only and
  hyphen form both had `breaking=False`; one guard: `feat:` whose subject
  mentions the footer stays non-breaking).

Verification:

- `python3 -m pytest -o addopts="" -q` → 238 passed (235 before).
- E2E in a temp repo: commit `BREAKING CHANGE: drop the --legacy flag`
  renders `- drop the --legacy flag (5276c8f)` under Breaking Changes,
  exit 0.

## Next

- Review findings on PR #2, or a tag/ref edge from the plan.

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence; the repository still has none.
- Delete the untracked workspace scratch file `CL.md` (approval-gated).
- Post the shift comment on PR #2 if wanted.
