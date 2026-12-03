# PROGRESS

Handoff log for the changelogforge builder shifts. Repository:
`TheVaibhavKapoor/changelogforge-commit-to-release-notes-generator`.
The builder never merges; PRs wait for the changelogforge daily reviewer.

**Push is refused for this shift** (the approval gate cannot be answered while
the routine runs). Everything below is committed in the local clone
`/tmp/cfn`; the copy of the same files in this workspace is the reviewable
state. Until the branch is pushed, GitHub still shows PR #2 at `34d8c52`.

## Done

- 2026-11-28: Phase 1 (offline CLI over a tag range) — PR #1, open.
- 2026-11-29: `_clean` test + README Limits note — `e538223` on PR #1.
- 2026-11-30: Phase 3 (`--changelog`, duplicate refusal, `--dry-run`,
  previous-tag discovery) — PR #2, open; leading `## [Unreleased]` fix —
  `e638925`, `47b0d90`.
- 2026-12-01: Phase 4 — `--to` defaults to `HEAD`, `check --json` — `29e3832`.
- 2026-12-02: `\x1f` data-loss bug in a commit message — `5854944`.
- 2026-12-03 (this shift): Phase 5, the `[Unreleased]` section —
  `bb6ecde`, **local only**:

  ```text
  bb6ecde feat(cli): refresh the Unreleased section with --unreleased
   CHANGELOG.md                |   4 ++
   README.md                   |  44 +++++++++++++++
   changelogforge/changelog.py |  61 +++++++++++++++++++++
   changelogforge/cli.py       |  67 +++++++++++++++++++++-
   docs/PLAN.md                |  24 +++++++-
   tests/test_changelog.py     |  50 ++++++++++++++++-
   tests/test_cli.py           | 131 ++++++++++++++++++++++++++++++++++++++++++++
   7 files changed, 376 insertions(+), 5 deletions(-)
  ```

## What Phase 5 is

`changelogforge generate --changelog FILE --unreleased` rewrites the body of
the `[Unreleased]` section from the newest tag (or `--from`) to `--to`
(default `HEAD`). New pure function `set_unreleased()` in
`changelogforge/changelog.py`; the CLI branch is `_write_unreleased()`.

- Idempotent: a second run on the same history leaves the file byte-identical,
  so it is safe in CI or a pre-commit hook.
- A file with no `[Unreleased]` section gets one above its newest release; a
  file with no title gets `# Changelog`; CRLF files stay CRLF.
- Draft `###` subsections under the section are replaced, not appended.
- The heading keeps the file's own spelling (`## Unreleased` is not renamed).
- `--release-version` / `--date` are refused with `--unreleased` (exit 2, no
  heading date to write), and `--unreleased` without `--changelog` exits 2.
- A range with no user-facing changes leaves the file untouched and prints
  `changelogforge: no user-facing changes in this range, FILE was not changed`
  on stderr, exit 0.
- `--dry-run` prints the whole updated file on stdout, writes nothing.

## Proof

Red first, before either implementation existed:

```text
$ python3 -m pytest -q
E   ImportError: cannot import name 'set_unreleased' from 'changelogforge.changelog'
ERROR tests/test_changelog.py
```

Green after:

```text
$ python3 -m pytest -o addopts="" -q          # in this workspace and in /tmp/cfn
128 passed in 1.59s
```

New tests (13): 6 in `tests/test_changelog.py` (replace body, idempotent,
create above newest release, replace subsections, CRLF, empty file gets a
title) and 7 in `tests/test_cli.py` (rewrite from newest tag, byte-identical
second run, `--dry-run`, needs `--changelog`, refuses `--release-version`,
refuses `--date`, nothing to report leaves the file alone).

Real run on a scratch repo (`v1.0.0`, then `feat(api): add health endpoint`,
`fix: keep empty repos working (#14)`), whose `CHANGELOG.md` held a stale
`- old note`:

```text
$ python3 -m changelogforge generate --repo $work --changelog $work/CHANGELOG.md --unreleased
$ cat $work/CHANGELOG.md
# Changelog

## [Unreleased]

### Features

- **api**: add health endpoint (0947796)

### Bug Fixes

- keep empty repos working (#14) (1e86bcf)

## [v1.0.0] - 2026-01-05

### Features

- first release

$ md5sum $work/CHANGELOG.md   # second run
21c58a4730ac3b77b0067cd1c729a25c  CHANGELOG.md
$ md5sum $work/CHANGELOG.md   # third run
21c58a4730ac3b77b0067cd1c729a25c  CHANGELOG.md
```

Refusals, verbatim:

```text
$ changelogforge generate --repo $work --changelog $work/CHANGELOG.md --unreleased --release-version v2.0.0
changelogforge: --release-version cannot be combined with --unreleased; it has no heading or date
exit=2
$ changelogforge generate --repo $work --unreleased
changelogforge: --unreleased only applies with --changelog
exit=2
```

Packed install this shift (fresh venv, `pip install` of the tree):

```text
$ /tmp/.../venv/bin/changelogforge --help
usage: changelogforge [-h] [--version] command ...
$ /tmp/.../venv/bin/changelogforge generate --repo $work --changelog $work/CHANGELOG.md --unreleased --dry-run
... ## [v1.0.0] - 2026-01-05 ...
exit=0
```

## In progress

Nothing half-written. Tree matches `bb6ecde`; `git status -s` is clean and the
branch is `ahead 11` of `origin/feat/offline-changelog-cli`.

## Next

1. Push `feat/changelog-file-maintenance` (needs a person: approval). That adds
   `e638925`, `47b0d90`, `29e3832`, `5854944`, `bb6ecde` to PR #2 and lets CI
   run on Python 3.10/3.12/3.13.
2. Then: PR #1 review, PR #2 review, merge order — reviewer's job.
3. After merge, the next useful item: `CHANGELOG.md` has two separate
   `### Fixed` subsections in `[Unreleased]` (lines 31 and 38 before this
   shift) — merge them when the file is next edited, so the tool's own output
   stays one subsection per type.
4. Open question from PR #2 review, still unchecked: duplicate detection
   matches `## [1.1.0]` and `## v1.1.0` but not a heading with a trailing
   comparison link. Verify against a real file before calling it a bug.

## Decisions

- `--unreleased` is a flag on `generate`, not a new subcommand: it is the same
  computation with a different destination.
- The section body is **replaced**, never merged, because that is the only way
  to make a second run byte-identical; the file's older releases are never
  touched.
- No `--json` here: `--json` with `--changelog` was already refused in Phase 3,
  and the output is a file, not a report.
- Empty range returns 0 and leaves the file alone rather than emptying the
  section: deleting a person's draft notes is worse than a stale note.
- One commit this shift (`bb6ecde`), well under the 8/day limit.

## Needs you

- Approve the push: `cd /tmp/cfn && git push origin feat/changelog-file-maintenance`.
- Review and merge PR #1, then PR #2 (reviewer's job, not the builder's).
- Decide the licence: no `LICENSE` file and no `license` field in
  `pyproject.toml`.
