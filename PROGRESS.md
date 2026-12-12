# PROGRESS — changelogforge builder shift, 2026-12-12

Branch: `feat/changelog-file-maintenance` (PR #2, open, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Two phases, both on PR #2. Phase 12 was written last shift but left
uncommitted; this shift committed and pushed it, then did Phase 13.

### Phase 12 (head `0058477`, CI run 48939282194 green on 3.10/3.12/3.13)

`fix: read fenced code blocks as text, not changelog structure`

- `changelogforge/changelog.py` — `_fenced_lines()` follows the CommonMark
  closing rule; the release scan, the duplicate check and the `[Unreleased]`
  bounds skip fenced lines.
- Tests: `tests/test_changelog.py` (8 cases, 6 red first), one CLI case.

### Phase 13

`fix: --dry-run prints exactly the bytes the write stores`

- `changelogforge/cli.py` — `_changelog_bytes()` builds the exact file bytes
  (BOM when the file has one, UTF-8); `_print_changelog_bytes()` writes them to
  `sys.stdout.buffer`, falling back to text when stdout has no buffer. Both
  `--changelog` dry-run paths (release and `--unreleased`) use it.
- `tests/test_cli.py` — 3 cases written first, 3 red: BOM kept on the release
  path, BOM kept on the `--unreleased` path, dry-run bytes equal to the file a
  real write produces.

Before: `--dry-run` on a BOM file printed `ef 67 23 20`… i.e. `# Cha`, while
the write stored `ef bb bf 23 20`. `generate --changelog F --dry-run > F` lost
the BOM.

After (real run in /tmp/p13b):

```
dry_exit=0
write_exit=0
bytes identical
 ef bb bf 23 20
changelogforge: dry run, /tmp/p13b/D.md was not written
help_exit=0
noargs_exit=2
```

Docs: README option table and Limits, CHANGELOG `### Fixed`,
`docs/PLAN.md` Phase 13.

## Check

- `python3 -m pytest -o addopts="" -q` → **187 passed** (final run after all
  edits).
- Fresh venv `pip install /tmp/cfn`: `changelogforge --help` exits 0;
  `--dry-run` on a BOM file prints `ef bb bf 23` and exits 0.

## Next

- Phase 14 candidate: `--release-version Unreleased` on a changelog without an
  `[Unreleased]` section writes `## [Unreleased] - 2026-12-12`, a dated
  "unreleased" heading that never becomes a release; decide whether to refuse
  the name or accept it.
- Also open: `generate --changelog` keeps an existing `[1.0.0]` heading's
  compare link without checking it points at the release being written.

## Decisions

- A dry run is a promise about bytes: print the same bytes, not a rendering
  that is close. Redirecting it over the file must be safe.
- Write through `sys.stdout.buffer` and fall back to text only when there is no
  buffer, so a non-UTF-8 locale cannot fail the dry run.

## Needs you

1. Merge PR #1, then PR #2 (builder never merges).
2. Pick a licence; the repository still has none.
3. Post the shift comment on PR #2 if the run could not (text is the summary
   above; the `gh pr comment` call is in the shift report).
