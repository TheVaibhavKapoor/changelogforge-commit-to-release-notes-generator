# PROGRESS — changelogforge builder shift, 2026-12-14

Branch: `feat/changelog-file-maintenance` (PR #2, open, mergeable, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Phase 15, two commits on PR #2: `656541d`
(`fix: read a release heading indented by up to three spaces`) and `a7cb95d`
(`docs: phase 15, indented release headings`).
CI run 49223938258 green on 3.10, 3.12 and 3.13; PR #2 mergeable.

The bug: Markdown lets an ATX heading start with up to three spaces, and
`_H1` already accepted that for the title, but the release scan, the duplicate
check, `_insert_index()` and the `[Unreleased]` bounds all compared with
`line.startswith("## ")` at column 0.

Reproduced on the old code: a changelog holding `   ## [v1.0.0] - 2020-01-01`
and a run for v1.0.0 exited 0 and wrote a **second** v1.0.0 section; a new
release went above the indented heading's body as if it had no heading.

- `changelogforge/changelog.py` — `_HEADING` is now `^ {0,3}##\s+`, new
  `_is_h2()` (`^ {0,3}##(?:\s|$)`) and `_ATX` (`^ {0,3}#{1,6}(?:\s|$)`) replace
  every column-0 `startswith` check. Four-space indented `##` lines stay code
  and are still read as text — the 0–3 window matches CommonMark.
- Tests first: `tests/test_changelog.py` +4 (3 red on the old code) and
  `tests/test_cli.py` +1 (red):
  `test_a_heading_with_leading_spaces_is_the_same_release`,
  `test_a_release_goes_above_an_indented_heading_and_keeps_it`,
  `test_set_unreleased_replaces_the_body_of_an_indented_section`,
  `test_a_four_space_indented_heading_is_code_not_a_release` (guard, green both
  ways), `test_changelog_refuses_a_version_listed_in_an_indented_heading`
  (exit 1, file byte-identical).
- README (heading matching and Limits), CHANGELOG, `docs/PLAN.md` Phase 15.

Proof:
- `pytest -o addopts="" -q` → 201 passed.
- CI 49223938258: `test (3.10)`, `test (3.12)`, `test (3.13)` all success.
- Fresh venv `pip install .` then real runs: `--help` 0; indented duplicate
  exits 1 with `already has a section at line 3` and the file untouched;
  the v1.1.0 run inserts above `  ## [v1.0.0]` and keeps it.
- Real CLI on the old code showed the duplicate section (exit 0); the same
  input on the new code is refused.

## In progress

Nothing half-written. The four shifted files are committed and pushed.

## Next

Take the next item from `docs/PLAN.md`. Remaining candidates, none started:
1. A tab-indented `##` line is code (tab = 4 columns) — check whether the
   current ` {0,3}` window handles it the way CommonMark does and pin it.
2. `repo_url`/`--repo-url` containing `)` or `[` breaks the generated commit
   link, since the URL goes into `[text](url)` unescaped — refuse or
   percent-encode.
3. Setext headings (`Title\n=====`): confirm they are out of scope and say so
   in README Limits, or support them.

## Decisions

- 0–3 leading spaces count as an ATX heading; 4+ is code. This mirrors the
  `_H1` predicate that was already there and CommonMark, rather than inventing
  a third rule.
- No new CLI flags; this only changes what the existing scans recognise.

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- The shift comment on PR #2 is gated: `cd /tmp/cfn && GH_TOKEN="$GITHUB_TOKEN" gh pr comment 2 --body-file /tmp/pr2body.md` (or ask for it by name).
- Pick a licence; the repository still has none.
