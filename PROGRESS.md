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
  previous-tag discovery) — PR #2, open; leading `## [Unreleased]` fix.
- 2026-12-01: Phase 4 — `--to` defaults to `HEAD`, `check --json` — `29e3832`.
- 2026-12-02: `\x1f` data-loss bug in a commit message — `5854944`.
- 2026-12-03: Phase 5, the `[Unreleased]` section — `bb6ecde`.
- 2026-12-04 (this shift): Phase 6, changelog files from another platform —
  `4613edb`, plus `0a9db41` (handoff) and `0111bc4` (merged the duplicate
  `### Fixed` section under `[Unreleased]`), **local only**. Branch
  `feat/changelog-file-maintenance`, now 15 commits ahead of
  `origin/feat/offline-changelog-cli` and 10 ahead of where PR #2 last saw it.

## What Phase 6 is

Three real defects in the `--changelog` path, all found by running the CLI on
files a person would actually have:

1. **CRLF was silently rewritten to LF.** The CLI used `Path.read_text()`,
   which translates `\r\n` to `\n` on read, so `insert_release()` never saw a
   single `\r` and the README promise "CRLF files stay CRLF" was false in a
   real run. The file is now read and written as bytes (`_read_changelog_file`,
   `_write_changelog_file` in `changelogforge/cli.py`).
2. **A non-UTF-8 changelog crashed with a traceback.** `read_text()` raises
   `UnicodeDecodeError`, which is a `ValueError` and was not caught, so a
   Latin-1 file printed a Python stack trace. It now prints one line and exits
   1, and the file is left byte-identical:
   `changelogforge: cannot read FILE: it is not valid UTF-8 (invalid continuation byte at byte 44); save it as UTF-8 and retry`
3. **A leading UTF-8 BOM hid the title.** `\ufeff# Changelog` does not start
   with `"# "`, so `_insert_index()` fell through to index 0 and
   `--unreleased` wrote `## [Unreleased]` *above* the document title. The BOM
   is now stripped for matching and written back at the start of the file.

Plus one smaller one in the same code path: a title followed by an intro
paragraph (`# Changelog` / blank / `All notable changes here.`) got a release
or `[Unreleased]` section wedged between the two. `_insert_index()` in
`changelogforge/changelog.py` now keeps the title's first paragraph with the
title.

## Proof

Red first, 5 new tests, against the unfixed code:

```text
$ python3 -m pytest tests/test_cli.py tests/test_changelog.py -o addopts="" -q \
    -k "crlf or utf8 or intro or bom or below_the_title"
E  AssertionError: assert False = <built-in method startswith of bytes object>(b'\xef\xbb\xbf# Changelog\r\n...')
E  AssertionError: assert False  # result.startswith("# Changelog\n\nAll notable ...")
```

Green after, whole suite:

```text
$ python3 -m pytest -o addopts="" -q
133 passed in 1.67s
```

Five new tests: `test_changelog_keeps_crlf_line_endings_in_a_real_run`,
`test_changelog_that_is_not_utf8_exits_one_and_is_left_alone`,
`test_unreleased_stays_below_a_title_and_its_intro`,
`test_unreleased_keeps_a_leading_bom` (all `tests/test_cli.py`, real repo and
real file), and `test_release_goes_below_the_title_intro_when_there_are_no_releases`
(`tests/test_changelog.py`).

Real run on a BOM + CRLF file (`v1.0.0` tagged, then `fix: second`), release
first and then `--unreleased`:

```text
$ python3 -m changelogforge generate --repo $work --to HEAD \
    --changelog $work/CHANGELOG.md --release-version v1.1.0 --date 2026-02-03
release_exit=0
$ python3 -m changelogforge generate --repo $work --to HEAD \
    --changelog $work/CHANGELOG.md --unreleased
unreleased_exit=0
$ head -c 90 CHANGELOG.md | od -c | head -4
0000000 357 273 277   #       C   h   a   n   g   e   l   o   g  \r  \n
0000020  \r  \n   A   l   l       n   o   t   a   b   l   e       c   h
0000040  a   n   g   e   s       h   e   r   e   .  \r  \n  \r  \n   #
0000060  #       [   U   n   r   e   l   e   a   s   e   d   ]  \r  \n
```

BOM kept, every `\r\n` kept, intro kept with the title, section below it.
A Latin-1 file, same repo:

```text
$ python3 -m changelogforge generate --repo $work --to HEAD \
    --changelog $work/l1.md --release-version v1.1.0 --date 2026-02-03
changelogforge: cannot read /tmp/.../l1.md: it is not valid UTF-8 (invalid continuation byte at byte 44); save it as UTF-8 and retry
latin1_exit=1
file_untouched=yes
```

Packed install this shift (fresh venv, `pip install` of the tree):

```text
$ .../venv/bin/changelogforge --help
usage: changelogforge [-h] [--version] command ...
help_exit=0
$ .../venv/bin/changelogforge generate --repo $work --changelog $work/CHANGELOG.md \
    --release-version v1.1.0 --date 2026-02-03 --dry-run
# Changelog

## [v1.1.0] - 2026-02-03
changelogforge: dry run, /tmp/.../CHANGELOG.md was not written
dry_exit=0
dry_file_untouched=yes
$ .../venv/bin/changelogforge generate ...   # without --dry-run
write_exit=0
```

## In progress

Nothing half-written. `git status -s` is clean at `4613edb`.

## Next

1. Push `feat/changelog-file-maintenance` (needs a person: approval). That adds
   10 commits, `e638925` .. `0111bc4` (15 ahead of `feat/offline-changelog-cli`),
   to PR #2 and lets CI run on Python 3.10/3.12/3.13.
2. Then: PR #1 review, PR #2 review, merge order — reviewer's job.
3. Next code item, unverified and so not fixed: duplicate detection matches
   `## [1.1.0]` and `## v1.1.0` but not a heading with a trailing comparison
   link such as `## [1.1.0] - 2026-02-03 ([diff](...))`. Check against a real
   file before calling it a bug.
4. Candidate after that: `--changelog` on a file whose release headings are
   `#1.0.0`-style (no space after `##`) — `_insert_index` looks for `"## "` and
   `_HEADING` allows `##\s+`; pick one spelling and document it. Not a bug in
   any file this tool writes, so it stays a question until someone hits it.

## Decisions

- Read and write the changelog as bytes, not with `read_text()`/`write_text()`:
  that is the only way to keep CRLF and a BOM exactly as the file had them, and
  it makes the decode failure an explicit, catchable point.
- A leading BOM is preserved rather than dropped: the tool only adds a section,
  so every byte of the original file stays where the author put it.
- The intro paragraph of a titled file belongs to the title; new sections go
  after it, never between title and description.
- Invalid UTF-8 is exit 1 (a file problem, like "cannot be written"), not 2
  (a usage problem): the command line was fine, the input file was not.
- One commit this shift (`4613edb`), well under the 8/day limit.

## Needs you

- Approve the push: `cd /tmp/cfn && git push origin feat/changelog-file-maintenance`.
- Review and merge PR #1, then PR #2 (reviewer's job, not the builder's).
- Decide the licence: no `LICENSE` file and no `license` field in
  `pyproject.toml`.
