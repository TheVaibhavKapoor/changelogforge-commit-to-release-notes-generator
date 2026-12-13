# PROGRESS — changelogforge builder shift, 2026-12-13

Branch: `feat/changelog-file-maintenance` (PR #2, open, mergeable, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Phase 14, one commit on PR #2: `25a848f`
(`fix: add the missing changelog title, name a directory, refuse Unreleased`).
CI run 49074643341 green on 3.10, 3.12 and 3.13; PR #2 mergeable.

This shift closed the two review findings still open on PR #2 and the
`Unreleased` question the last shift left open:

1. **The README promised a title the code never added.** A changelog file with
   no `# Changelog` (starting straight at `## [v1.0.0]`) got the new release
   inserted with no title at all.
   - `changelogforge/changelog.py` — new `_has_title()` (a level-1 heading
     outside a fence) and `_with_title()`; `insert_release()` and
     `set_unreleased()` both use it. A custom title (`# Release history`) is
     kept; a `#` line inside a fenced block does not count; CRLF is preserved.
   - Tests: `tests/test_changelog.py` +4 cases, 3 red first
     (`test_a_file_without_a_title_gets_one`,
     `test_a_custom_title_is_kept_and_not_duplicated`,
     `test_a_fenced_title_does_not_count_as_the_title`,
     `test_set_unreleased_adds_a_missing_title`).

2. **`--changelog DIR` said "does not exist".** Now exits 2 with
   `is a directory; point --changelog at a file`; a missing path keeps its
   old message. Tests: 2 in `tests/test_cli.py` (1 red).

3. **`--release-version Unreleased` wrote a dated lie.**
   `## [Unreleased] - 2026-12-13` looks like a release; a later `--unreleased`
   run refreshed the body and kept the stale date.
   - `changelogforge/cli.py` — `_heading_version()` refuses `Unreleased` in
     any case, bracketed or not, exit 2, pointing at `--unreleased`; the file
     is left byte-identical.
   - Tests: 3 parametrised cases (2 red) in `tests/test_cli.py`.

Docs: README (release-version and title paragraphs), CHANGELOG (three Fixed
entries folded into the existing `### Fixed`), `docs/PLAN.md` Phase 14.

## Check

- `python3 -m pytest -o addopts="" -q` → **196 passed** (was 187).
- Focused runs were red before the fix: 3 of 4 title cases, 1 of 2 directory
  cases, 2 of 3 Unreleased cases.
- Fresh venv `pip install /tmp/cfn` (the pushed tree): `changelogforge --help`
  exits 0; a titleless file gains `# Changelog`; `--release-version Unreleased`
  exits 2; `--changelog DIR` exits 2 with `is a directory`.
- Real runs in /tmp/u-repro: CRLF file keeps CRLF when the title is added.

## In progress

Nothing half-done. Working tree clean on the branch.

## Next

Phase 15 candidates, in rough value order:

1. An **indented four-space code block** with a `##` line still reads as a
   heading (documented in README Limits). Fenced blocks are handled; indented
   blocks are not.
2. `check --json` has no `--json` for `generate`; decide whether the output
   contract needs one (probably not — generate writes Markdown).
3. Config `repo_url` is only checked for whitespace; a URL with `)` or `[`
   could still break the `[version](url)` link — verify and refuse if real.

## Decisions

- `--release-version Unreleased` is **refused**, not accepted without a date:
  it is not a version, `--unreleased` exists for exactly that job, and every
  other bad version value already exits 2.
- A directory passed to `--changelog` keeps exit 2 (same as a missing file)
  but says which of the two it is.

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence; the repository still has none.
