# PROGRESS — changelogforge builder shift, 2026-12-10

Branch: `feat/changelog-file-maintenance` (PR #2, green, **not merged**).
Base of this shift's work: `f1e07ee`. Head now: `51996cf`.

## Done this shift

Phase 11: two places where text in the config was written into
`CHANGELOG.md` as structure instead of text.

### `[sections]` title / `other_title` with a line break

`changelogforge/config.py`

- A title is a `### ` heading, so a `\n` inside it started a `## ` heading
  of its own. `fix = "Fixes\n## [9.9.9] - 2026-12-31"` wrote a fake release
  section, exit 0, and the duplicate check then said
  `version 9.9.9 already has a section` — a release that never happened.
- New public `title_problem()`: a title with any control character
  (including `\n`, `\r`, `\t`) is refused, exit 2,
  `section title for 'fix' must be one line without control characters, got '\n'`.
  Applied to every `[sections]` title and to `other_title`.

### `repo_url` / `--repo-url` with a space or line break

`changelogforge/config.py`, `changelogforge/cli.py`

- The URL is the destination of `([sha](URL/commit/SHA))`; a space or break
  ends it early, so `https://example.com/acme/app\n## [8.8.8] ...` produced a
  broken link and a fake `## [8.8.8]` line in the file.
- New public `repo_url_problem()`, shared by the config loader and
  `_generate()` so file and flag give the same message:
  `--repo-url must be one URL without line breaks, got '\n'` /
  `must not contain spaces, got 'https://example.com/acme app'`. Exit 2.

## Proof

```
$ cd /tmp/cfn && python3 -m pytest -o addopts="" -q
176 passed in 2.87s
```

Before the fix the same targeted run was red on 9 of the 10 new tests
(`DID NOT RAISE ConfigError`, and `assert 0 == 2` for the CLI cases); the
tenth (`test_ordinary_titles_and_urls_are_still_accepted`) passed both ways
and is there to catch false positives.

Real runs (temp repo, tag `v0.1.0`, one `fix:` commit further):

```
$ changelogforge generate --from v0.1.0 --to HEAD --changelog CHANGELOG.md \
      --release-version v0.2.0 --date 2026-12-10
changelogforge: .changelogforge.toml: section title for 'fix' must be one \
line without control characters, got '\n'
exit=2     # CHANGELOG.md sha256 unchanged
$ changelogforge generate ... --repo-url "https://x.test/a\nb"
changelogforge: --repo-url must be one URL without line breaks, got '\n'
exit=2
$ [valid config: repo_url + fix = "Bug Fixes (core) & API"] \
      generate ... --release-version v0.2.0 --date 2026-12-10
exit=0
# ## [v0.2.0] - 2026-12-10
# ### Bug Fixes (core) & API
# - beta ([5daec68](https://example.com/acme/app/commit/5daec68d8b5f77e48f40409bb516a65a74f7a455))
```

Installed check: fresh venv, `pip install /tmp/cfn`, `changelogforge --help`
exit 0, both refusals reproduce with exit 2, changelog untouched.

CI: 48484381688 `success` on `1383919`, 48484544543 `success` on `51996cf`
(3.10 / 3.12 / 3.13); PR #2 `MERGEABLE`.

Commits:

- `80ecdbb` fix: refuse config text that can restructure the changelog
- `1383919` docs: Phase 11 — one-line titles and a single-URL repo_url
- `51996cf` docs: builder shift 2026-12-10 handoff

## Decision

- Refuse, do not sanitise: silently stripping a line break would keep a
  config that means something other than what it says. Same rule the tool
  already applies to `--release-version`.
- Tabs are refused too. A tab cannot start a heading, but it is the same
  "one line, no control characters" rule and no one wants one in a title.
- `repo_url` is stripped before the check, so a value that only *ends* in a
  newline is normalised rather than refused; a break inside the value is
  refused because the change is not a normalisation there.

## Next

- A fenced code block inside `CHANGELOG.md` that shows a `## ` line is still
  read as a release heading (`_insert_index` / `set_unreleased` scan every
  line). Same class as this shift: structure read out of text. Worth a
  Phase 12 with a fence-aware scan.
- `--release-version Unreleased` (any case) writes a dated `## [Unreleased]`
  section that `--unreleased` then rewrites; the two modes disagree about
  what that heading is. A guard refusing the name is small and testable.
- `--dry-run` prints the file without a leading BOM that the real write
  restores (`_read_changelog_file` / `_write_changelog_file`).

## Needs you

- Merge PR #1, then PR #2. The builder never merges.
- The PR #2 shift comment is written but was refused by the approval gate:
  run `cd /tmp/cfn && GH_TOKEN="$GITHUB_TOKEN" timeout 60 gh pr comment 2 --body "<the shift summary>"`.
- Pick a licence: no `LICENSE` file and no `license` field in `pyproject.toml`.
