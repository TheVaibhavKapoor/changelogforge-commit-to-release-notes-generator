# PROGRESS — changelogforge builder shift, 2026-12-16

Branch: `feat/changelog-file-maintenance` (PR #2, open, mergeable, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Phase 17 on PR #2: `57f3bc5` fix and tests, then this docs commit.

The bug: Markdown allows a setext heading — a text line underlined with `---`
(h2) or `===` (h1). The release scan only knew `## ` headings, so:

- a duplicate release written as `[v1.0.0] - 2026-01-02` over `---` was not
  refused and a second v1.0.0 section was added at exit 0;
- a `[v1.0.0]` line above an existing setext release was skipped or the new
  release landed below it;
- refreshing a setext `Unreleased` section replaced the heading line and lost
  its underline, turning it into a paragraph;
- a `Changelog` title underlined with `===` was not recognised, so
  `# Changelog` was added above it.

Now setext release and title headings are read as headings, and the underline
is kept.

- `changelogforge/changelog.py` — `_setext_heading()` finds the heading text
  (walking a multi-line paragraph back to its first line) and rejects indented
  code (4 spaces or a tab), blank lines, list items, quotes, fences, thematic
  rules, ATX lines and link reference definitions; `_h2_headings()` lists ATX
  and setext h2 headings; `_has_title()`, `_insert_index()`, `_section_span()`
  and the duplicate check use them; `set_unreleased()` writes back the whole
  setext heading including its underline.
- Tests first: `tests/test_changelog.py` +7 (6 red) and `tests/test_cli.py` +2
  (both red). Guard tests (passed both ways) pin a tab-indented `##` heading
  as code and `%zz` in `repo_url` as untouched in `tests/test_render.py`.
- README, CHANGELOG, docs/PLAN.md updated. README also corrected its stale
  claim that a four-space code block's `##` lines still read as headings.

## Checks run

- `python3 -m pytest -o addopts="" -q` → 225 passed (213 before).
- Manual CLI run on a temp repo with a setext v1.0.0: duplicate exits 1 with
  `version v1.0.0 already has a section at line 3`, new v1.1.0 exits 0 and is
  inserted above the setext heading, underline intact.
- CI for the pushed head: see PR #2 (n/a if push failed).

## Next

- Review any findings the daily reviewer leaves on PR #2.
- Check `_insert_index()` when a title is followed by a setext intro paragraph
  and no `## ` headings exist — covered by `_setext_heading` break, add a
  direct test if a bug appears.
- `--from`/`--to` on a repo with no tags, or a commit message with only a
  `BREAKING CHANGE:` footer and no type — look for the next real gap.

## Decisions

- Support setext rather than document-only: the duplicate and underline-loss
  failures are silent at exit 0, the same class as Phases 12 and 15.
- Multi-line paragraph above `---`: treated as a setext heading starting at
  the paragraph's first line, matching CommonMark; a version on a later line of
  that paragraph is not treated as the heading version.

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence; the repository still has none.
- Post the shift comment on PR #2 if it was not posted automatically.
