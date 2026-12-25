# PLAN

## Goal and users

`changelogforge` turns the git history between two refs into release notes.
It is for maintainers of small repos who write Conventional Commits and do not
want a hosted service, an API key or an AI call in their release process.

Working means: on a real repository, `changelogforge generate --from TAG --to TAG`
prints grouped release notes and exits 0, bad input exits 2 with a message on
stderr, and the repository's test suite passes.

## Scope

In scope now:

- Reading `git log FROM..TO` from a local repository, no network.
- Parsing Conventional Commits: type, scope, `!`, `BREAKING CHANGE:` /
  `BREAKING-CHANGE:` footers and trailing `(#123)` markers.
- Grouping into fixed sections and rendering markdown (optionally with commit
  links) or JSON.
- Merge commits skipped by default, `--include-merges` to keep them.
- `.changelogforge.toml` (or `--config`) for section titles/order, ignored
  types and `repo_url`; `changelogforge check` lists commits with no known type.
- Inserting a release into an existing `CHANGELOG.md` (`--changelog`), refusing
  versions already listed, with `--dry-run`.
- Refreshing the `[Unreleased]` section in that file from the newest tag to
  `--to` (`--unreleased`), idempotently.
- Picking the start ref from the newest tag before `--to` when `--from` is
  omitted, and reporting an ambiguous or missing tag instead of guessing.
- Documented exit codes: 0 ok, 1 write failure or check problems, 2 bad
  arguments, bad config or bad ref.

Out of scope for now:

- Any AI/LLM rewriting of commit messages and any paid API.
- GitHub API lookups, compare-view links, publishing to PyPI.
- Rewriting or reordering existing changelog sections. Only the body of the
  `[Unreleased]` section is rewritten; every other section is left as it is.

## Architecture

- Language: Python 3.10+, standard library only. Reason: zero install weight
  for a CI step and no dependency supply chain.
- `changelogforge/commits.py`: pure function `parse_commit` producing a frozen
  `Commit` dataclass. No I/O, fully unit tested.
- `changelogforge/gitread.py`: the only module that shells out. Runs
  `git rev-parse --verify` to validate refs, then `git log -z` with a
  `\x1f`-separated format, with a 60s timeout, and raises `GitError` carrying
  git's own message. `previous_tag` uses `git describe --tags --abbrev=0` and
  `git tag --points-at`.
- `changelogforge/render.py`: section ordering and markdown/JSON rendering.
  Breaking commits appear once, under Breaking Changes.
- `changelogforge/changelog.py`: pure text function `insert_release` that puts
  a new section above the older releases and refuses a duplicate version.
- `changelogforge/config.py`: reads `.changelogforge.toml` with `tomllib`
  (optional `tomli` on 3.10), validates keys and types, raises `ConfigError`.
- `changelogforge/cli.py`: argparse entry point (`generate`, `check`),
  `--version`, help text with examples, exit codes.
- Data model: no database. The input is git history; the output is text.
- Tests: pytest against real temporary git repositories (subprocess git), so
  range, tag and merge behaviour is exercised, not mocked.
- CI: GitHub Actions, Python 3.10/3.12/3.13, `pip install -e . && pytest`.
- Hosting: a pip-installable console script; runs locally or in CI.

## Risks and assumptions

- Commits that do not follow Conventional Commits land in "Other Changes";
  the tool cannot infer types without guessing or an AI call, which is
  explicitly out of scope.
- `\x1f`/NUL separators assume git >= 2.6; older git raises a clear error.
- A config file needs `tomllib` (3.11+) or `tomli` on 3.10; there is no runtime
  dependency, so on 3.10 without tomli the tool exits 2 with that message.
- The `--from` ref is excluded and `--to` included, matching `git log A..B`.
- Two tags on one commit make the previous release ambiguous; the run stops
  with both names rather than picking one, because a wrong range silently
  produces wrong notes.

## Phase 1: Offline CLI over a tag range

Goal: a working `changelogforge generate` with tests and CI on a real repo.

- [x] Tests first: parsing, git ranges, rendering, CLI exit codes.
- [x] `changelogforge.generate --from --to [--repo] [--output] [--json] [--repo-url] [--include-merges]`.
- [x] Conventional Commit parsing incl. breaking changes and PR numbers.
- [x] Markdown and JSON output, empty ranges reported as "No changes".
- [x] Exit codes 0/1/2 with messages on stderr.
- [x] GitHub Actions workflow running pytest on 3.10/3.12/3.13.
- [x] README documents only verified behaviour.

Acceptance: `changelogforge generate --from v1.0.0 --to v1.1.0` prints grouped
notes for a real repo; `--json` parses; unknown tag exits 2; `pytest` passes.

## Phase 2: Configurable sections and a `check` command

Goal: teams can rename/reorder sections and lint commit messages in CI.

- [x] `.changelogforge.toml` with `sections`, `ignore` types, `repo_url`.
- [x] `changelogforge check --from --to` exits 1 listing non-conventional subjects.
- [x] Tests first for config precedence, unknown types and the check exit code.
- [x] README updated from the same runs.

Acceptance: a repo with a config file renders custom section titles, and
`check` fails CI on a commit like "wip".

## Phase 3: Changelog file maintenance

Goal: prepend a release to an existing `CHANGELOG.md` without duplicates.

- [x] `--changelog CHANGELOG.md` inserts `## [v1.1.0] - YYYY-MM-DD` above older releases.
- [x] Refuse to write when the version heading already exists (idempotent reruns).
- [x] The heading is read for the version it names, so a compare link or a
      bracketed date (`## [1.0.0](compare-url) (2024-01-02)`, `## 1.0.0 (2024-01-02)`)
      no longer hides an existing release and a duplicate is still refused.
- [x] `--release-version`, `--date` and `--dry-run` pin the heading and make the write inspectable.
- [x] `--from` is optional: the newest tag before `--to` is used, and an ambiguous or missing tag is reported instead of guessed.
- [x] Tests first for insertion position, duplicate refusal, dry run and tag discovery.

Acceptance: running twice on the same range leaves the file byte-identical.

## Phase 4: Head defaults and machine-readable checks

Goal: the two most common invocations work without flags, and CI can parse
`check` output.

- [x] `--to` defaults to `HEAD`, so `changelogforge generate` is newest tag .. HEAD.
- [x] `changelogforge check --json` prints `from`, `to`, `commit_count`,
      `problem_count` and `problems[]` on stdout with an empty stderr.
- [x] Tests first for the default end ref (generate, check, `--changelog`).
- [x] README samples taken from real runs; one behaviour change documented:
      `--to` is no longer required.

Acceptance: `changelogforge generate` in a tagged repo prints notes for HEAD,
and `changelogforge check --from v1.0.0 --json | jq .problem_count` works.

## Phase 5: Keeping `[Unreleased]` in sync

Goal: a CI job can refresh the unreleased section on every push without
producing a diff it did not mean to.

- [x] `generate --changelog FILE --unreleased` rewrites the body of the
      `[Unreleased]` section from the newest tag (or `--from`) to `--to`.
- [x] Running it twice on the same history leaves the file byte-identical.
- [x] A file without the section gets one above its newest release; CRLF files
      stay CRLF; nested `###` subsections are replaced, not appended.
- [x] `--release-version` and `--date` are refused with `--unreleased`, and
      `--unreleased` without `--changelog` exits 2.
- [x] A range with no user-facing changes leaves the file untouched and says so
      on stderr.

Acceptance: `changelogforge generate --changelog CHANGELOG.md --unreleased` in
a tagged repo fills the section, and a second run changes nothing.

## Phase 6: Changelog files that were written on another platform

Goal: a `CHANGELOG.md` from a Windows or BOM-editing machine survives a run
unchanged apart from the new section.

- [x] A CRLF file stays CRLF; the file is read and written as bytes instead of
      through universal-newline translation.
- [x] A file that is not valid UTF-8 exits 1 with one stderr line naming the
      file and the byte, and is left byte-identical instead of a traceback.
- [x] A leading UTF-8 BOM is kept, and no longer hides the title from
      `--unreleased`.
- [x] A title followed by an intro paragraph keeps the paragraph with the
      title; release and `[Unreleased]` sections go below it.

Acceptance: `changelogforge generate --changelog CHANGELOG.md --release-version
v1.1.0` on a BOM + CRLF file leaves every original byte intact and adds the
release below the intro; a Latin-1 file is refused without being touched.

## Phase 7: Writes that cannot truncate the changelog

Goal: a run that fails while writing leaves the existing `CHANGELOG.md` exactly
as it was, whichever platform it came from.

- [x] `--changelog`, `--unreleased` and `--output` write to a temporary file in
      the target directory, `fsync` it and `os.replace` it into place, so the
      old file is never truncated by a failed write.
- [x] A failure during that write exits 1 with `changelogforge: cannot write
      FILE: ...` on stderr, leaves no `.tmp` file and leaves the old bytes
      unchanged.
- [x] The replacement keeps the permissions of the file it replaces; a new
      `--output` file gets `0o666` minus the umask.
- [x] A symlinked `CHANGELOG.md` keeps its link and the file it points at is
      the one replaced.

Acceptance: `changelogforge generate --changelog CHANGELOG.md --release-version
v1.1.0` on a `0640` file keeps `0640`; injecting a failing `os.replace` or
`os.fsync` exits 1 with the old file byte-identical and no temporary file left.

## Phase 8: Config sections that cannot silently merge

Goal: a `.changelogforge.toml` that would put two kinds of change in one
section is refused with the two type names, instead of merging them.

- [x] Two commit types with the same section title are rejected with exit 2;
      the message names both types and the title.
- [x] A section titled `Breaking Changes`, or `other_title = "Breaking
      Changes"`, is rejected: that heading belongs to breaking commits.
- [x] `other_title` may not repeat a section title, and a type may not be
      listed twice, including two spellings that differ only in case.
- [x] Section type names are lowercased, so `Feat` and `feat` both match a
      `feat` commit (before this they fell into `other_title`).

Acceptance: `changelogforge generate` with `[sections] feat = "Changes"` and
`fix = "Changes"` exits 2 naming `feat` and `fix`; with `Feat = "Shiny"` the
`feat` commits appear under `## Shiny`.

## Phase 9: Headings and notes that keep all their text

Goal: nothing the user typed is dropped or split when it reaches the file.

- [x] A wrapped `BREAKING CHANGE:` note keeps the lines below it, joined with
      single spaces, until the next commit-footer token (`Refs: #12`) or a
      blank line.
- [x] `--release-version` must be one line: a newline, a carriage return, a
      stray `[`/`]`, a control character or an empty value exits 2 with a
      message naming the flag, before the changelog is read.
- [x] A value already wrapped in brackets is unwrapped, so `[v1.1.0]` writes
      `## [v1.1.0]` and never `## [[v1.1.0]]`.
- [x] Tests first: 3 parser cases and 5 CLI cases, including the file staying
      byte-identical when the version is refused.

Acceptance: `generate --changelog` with `--release-version "[v0.2.0]"` writes
`## [v0.2.0] - DATE`, a release-version containing a newline exits 2 and
changes nothing, and a commit with a two-line breaking note renders both lines.

## Phase 10: `ignore` matched the way `[sections]` is matched

Goal: a type listed in `ignore` is dropped whatever its case, and an entry
that cannot name a type is refused instead of silently ignored.

- [x] `ignore` entries are lowercased and stripped, so `ignore = ["Chore"]`,
      `["chore"]` and `[" CHORE "]` all drop `chore` commits and all count as
      a known type for `check`.
- [x] A blank `ignore` entry (`["chore", ""]`, `["  "]`) exits 2 with a
      message naming `ignore` and an example, instead of being skipped.
- [x] Tests first: 3 config cases and 2 CLI cases (a dropped `chore` commit in
      any case, and `check` accepting `DOCS` as known).

Acceptance: with `ignore = ["Chore"]` in `.changelogforge.toml`,
`changelogforge generate` shows no chore commit, and
`ignore = ["chore", "  "]` exits 2 naming `ignore`.

## Phase 11: config and `--repo-url` text that can break the changelog

Goal: no config value can plant a release heading or a broken commit link in
`CHANGELOG.md`.

- [x] A section title or `other_title` containing a line break or another
      control character exits 2 with the file name, instead of writing a
      `## [9.9.9] - 2026-12-31` heading that the duplicate check then treats
      as a real release.
- [x] `repo_url` in the config, and `--repo-url`, are refused with exit 2 when
      they contain a space or a line break, which would end the markdown link
      and spill the rest of the value into the file as text.
- [x] Titles and URLs that are ordinary (punctuation, `&`, `:`, `.git`, `)`)
      still load, so the check has no false positives.
- [x] Tests first: 7 config cases and 3 CLI cases, including the file staying
      byte-identical when the value is refused.

Acceptance: `[sections] fix = "Fixes\n## [9.9.9] ..."` exits 2, the file is
unchanged, and `--repo-url "https://example.com/acme app"` exits 2 with
`--repo-url` on stderr and nothing on stdout.

## Phase 12: a fenced code block in `CHANGELOG.md` is text, not structure

Goal: a changelog that shows its own format in a code fence keeps working;
the example headings in it are never treated as releases.

- [x] A `## [1.0.0]` line inside a fenced block no longer blocks a release
      1.0.0 as a duplicate, and the new section is not inserted inside the
      fence.
- [x] `--unreleased` neither picks a fenced `## [Unreleased]` as the section
      nor stops a real section at a fenced heading; the fence's contents stay.
- [x] Both fence characters work (``` and `~~~`), a longer fence may contain a
      shorter one, and headings after a closed fence still count.
- [x] Tests first: 8 cases in `tests/test_changelog.py`, 6 red on the old
      reader.

Acceptance: `changelogforge generate --changelog CHANGELOG.md` on a file whose
intro shows a fenced `## [v0.0.1]` example inserts v0.0.1 above the real
releases and leaves the example block untouched.

## Phase 13: `--dry-run` prints exactly the bytes a write stores

Goal: the dry run stops being a close-enough rendering — a redirect of it over
the file produces the same file the tool itself would write.

- [x] `generate --changelog FILE --dry-run` prints the leading UTF-8 BOM when
      the file has one, instead of dropping it, and keeps CRLF line endings.
- [x] `generate --changelog FILE --unreleased --dry-run` does the same.
- [x] The output is written as UTF-8 bytes, so a non-UTF-8 locale cannot fail
      the dry run or change what is printed.
- [x] Tests first: 3 cases in `tests/test_cli.py`, all red on the old code; one
      compares the dry-run bytes with the file a real write produces.

Acceptance: on a BOM + CRLF changelog, `--dry-run` output and the file after a
real run are byte-identical, and `--dry-run` still writes nothing.

## Phase 14: a titleless changelog and two messages that told the wrong story

Goal: close the two review findings still open on PR #2, plus the `Unreleased`
version the last shift left as an open question.

- [x] `insert_release` and `set_unreleased` add `# Changelog` when the file has
      no level-1 heading — the README already promised this. A custom title
      (`# Release history`) is kept and a `#` line inside a fenced block does
      not count as the title.
- [x] `--changelog` pointing at a directory exits 2 with `is a directory`
      instead of the misleading `does not exist`; a missing path keeps its
      own message.
- [x] `--release-version Unreleased` (any case, with or without brackets) exits
      2 and points at `--unreleased`, instead of writing a dated
      `## [Unreleased]` heading that a later `--unreleased` run would refresh
      without ever fixing the date.
- [x] Tests first: 4 cases in `tests/test_changelog.py` (3 red) and 5 in
      `tests/test_cli.py` (4 red).

Acceptance: a titleless changelog gains `# Changelog` on the first write and
keeps it, a directory named as `--changelog` says so, and
`--release-version Unreleased` exits 2 leaving the file byte-identical.

## Phase 15: an indented release heading is still a release heading

Goal: a heading indented by up to three spaces is a heading in Markdown, and
`_H1` already said so for titles — but every release scan matched `## ` at
column 0 only.

- [x] `_HEADING` and the new `_is_h2()` accept up to three leading spaces; the
      release scan, the duplicate check, `_insert_index()` and the
      `[Unreleased]` bounds use it, and the title fallback now uses `_ATX`.
- [x] A four-space indented `##` line stays code (a guard test that passes both
      ways), so an example block is never a release.
- [x] Tests first: 4 cases in `tests/test_changelog.py` (3 red) and 1 in
      `tests/test_cli.py` (red), including the file staying byte-identical when
      the indented duplicate is refused.

Acceptance: `   ## [v1.0.0]` blocks a second v1.0.0 section with exit 1 and an
untouched file, a new release goes above it, and `--unreleased` refreshes an
indented `[Unreleased]` section instead of adding another one.

## Phase 16: a commit link cannot be cut short

Goal: `--repo-url https://example.com/acme)` produced
`[sha](https://example.com/acme)` — markdown ended the destination at the `)`,
printed the rest of the URL as text, and exited 0. A base URL is user data, so
the renderer must make it safe rather than trust it.

- [x] `render._link_destination()` percent-encodes `(`, `)`, `[`, `]`, `<`, `>`
      and `\` in the destination only; the base URL text elsewhere is untouched
      and an already-encoded `%28` is not encoded twice.
- [x] Tests first: 10 cases in `tests/test_render.py` (parametrised over the
      seven characters, the confirmed `)` truncation, and the no-double-encode
      guard) and 2 in `tests/test_cli.py`, all red before the change.
- [x] Verified with a CommonMark parser (markdown-it-py, not a dependency):
      `)`, `(` and brackets in the URL now yield one link whose `href` is the
      full commit URL; before, `)` yielded `https://example.com/acme`.

Acceptance: `generate --repo-url 'https://example.com/acme(rg'` and the same
with `)` write a changelog whose commit link still ends in the 40-character SHA,
and `--changelog` inserts that release normally.

## Phase 17: setext headings are headings

Goal: Markdown also writes a heading as a text line underlined with `===`
(level 1) or `---` (level 2). Those headings were invisible to the release
scan, so a setext release could be duplicated and a setext `[Unreleased]`
section lost its underline when refreshed.

- [x] `_setext_heading()`, `_h2_headings()` and `_has_title()` recognise setext
      headings outside fenced blocks and reject indented code, blank lines,
      list items, rules and link reference definitions as heading text; the
      duplicate check, `_insert_index()`, `_section_span()` and `set_unreleased()`
      all use them, and a setext `[Unreleased]` heading keeps its underline.
- [x] Tests first: 7 cases in `tests/test_changelog.py` (6 red) and 2 in
      `tests/test_cli.py` (both red), including the file staying byte-identical
      when a setext duplicate is refused.
- [x] Guard tests pin a tab-indented `##` heading as code and an existing `%zz`
      in `repo_url` as untouched by link encoding.

Acceptance: a duplicate listed under a `---` underline exits 1 with the file
untouched, a new release goes above it, a `===` title is kept without adding
`# Changelog`, and `--unreleased` keeps a setext heading's underline.

## Phase 18: config read errors name the file and the fix

Goal: a `.changelogforge.toml` saved in a non-UTF-8 encoding (Latin-1, UTF-16)
failed with the bare Python codec error, `changelogforge: 'utf-8' codec can't
decode byte ...`, which named neither the file nor what to do; `--config DIR`
said the file was "not found".

- [x] `load_config()` catches `UnicodeDecodeError` and raises `ConfigError`
      naming the file, the byte and the reason, telling the user to save it as
      UTF-8; exit code stays 2 and stdout stays empty.
- [x] A path that is a directory — passed to `--config` or sitting at
      `.changelogforge.toml` — is refused with "is a directory" instead of
      "not found" or silently ignored.
- [x] Tests first: 2 in `tests/test_config.py` and 2 in `tests/test_cli.py`,
      all red before the change, plus a test for a directory at the default
      config path.

Acceptance: a Latin-1 config exits 2 with stderr naming the file and "save it
as UTF-8"; `--config DIR` exits 2 saying it is a directory.


## Phase 19: short SHAs and hex-named tags as `--to`

Goal: a `--to` ref that is a 4–6 character commit abbreviation (git resolves
those) was written as the version label in `## [abc12]`, while a tag named
with hex digits (7+ characters) was refused for `--release-version`.

- [x] `gitread.is_tag(repo, ref)` checks `refs/tags/<ref>`.
- [x] `_looks_like_commit_id()` matches 4–40 hex digits, and the CLI only
      demands `--release-version` when the ref is not an existing tag.
- [x] Tests first: 1 in `tests/test_gitread.py` pair and 3 cases in
      `tests/test_cli.py` (short SHA red, 7-char hex tag red, 4-char tag green).

Acceptance: `--to <5-char sha> --changelog FILE` exits 2 naming
`--release-version` with the file untouched; `--to abcd` and `--to abcdef0`
when those are tags write `## [abcd]` / `## [abcdef0]`.

## Phase 20: a footer-only `BREAKING CHANGE:` commit

Goal: a commit whose entire message is `BREAKING CHANGE: …` (no body, no
blank line) was listed under Other Changes with the footer token as text,
and `BREAKING-CHANGE: …` was parsed as a conventional type named "breaking".

- [x] `parse_commit()` treats a footer-only message as an explicit breaking
      marker: breaking, the note as the description, no duplicate sub-note.
- [x] `BREAKING-CHANGE: …` wins over the conventional pattern (its type
      pattern allows hyphens) and is read the same way.
- [x] Tests first: 3 cases in `tests/test_commits.py` (two red before the
      change, one guard for a subject that merely mentions the footer).

Acceptance: a commit `BREAKING CHANGE: drop the --legacy flag` renders
`- drop the --legacy flag (sha)` under Breaking Changes at exit 0.

## Phase 21: flags given an empty value are errors, not omissions

Goal: `--release-version ""`, `--date ""`, `--repo-url ""` and `--from ""`
were treated as if the flag were left out and silently fell back to `--to`,
today's date, the config URL or the newest tag, at exit 0.

- [x] `_release_option_problem()` and `--date` check `is not None`, so an
      empty value is validated and refused with exit 2.
- [x] `--from ""` is passed to git (which refuses to resolve it) instead of
      falling back to `previous_tag`; `--release-version ""` is passed to the
      heading validator instead of falling back to `--to`.
- [x] `repo_url_problem("")` reports an empty URL, so `--repo-url ""` exits 2.
- [x] Tests first: 6 cases in `tests/test_cli.py` (all red before the change).

Acceptance: each empty-value flag exits 2 with a message naming the flag and
stdout empty; valid flags still exit 0.

## Phase 22: `--to refs/tags/NAME` writes the bare tag name

Goal: `generate --to refs/tags/v1.1.0 --changelog CH.md` wrote
`## [refs/tags/v1.1.0] - DATE`, because the tag check only looked for
`refs/tags/<given>` and did not recognise the full ref spelling already used.

- [x] `gitread.tag_name(repo, ref)` returns the tag name for `v1.0` and
      `refs/tags/v1.0` (using `show-ref --verify`, so `v1.0^{}` is not one),
      or None; `is_tag` delegates to it.
- [x] The changelog version label uses that bare tag name, and a hex-named
      tag given as `refs/tags/abcdef0` no longer asks for `--release-version`.
- [x] Tests first: 3 in `tests/test_gitread.py` and 3 in `tests/test_cli.py`.

Acceptance: `--from v1.0.0 --to refs/tags/v1.1.0 --changelog CH.md` writes
`## [v1.1.0] - DATE` at exit 0; a missing `refs/tags/v9.9.9` exits 2 with
the file untouched.

## Phase 23: branch and peeled ref spellings write the bare name

Goal: `--to refs/heads/main --changelog CH.md` wrote
`## [refs/heads/main] - DATE`, and `--to v1.1.0^{}` (a peeled annotated
tag) wrote `## [v1.1.0^{}] - DATE`, even though both name a real tag or
branch.

- [x] `gitread.ref_label(repo, ref)` returns the bare tag or branch name for
      `v1.0`, `refs/tags/v1.0`, `tags/v1.0`, `refs/heads/main`,
      `heads/main` and peeled forms (`v1.0^{}`, `v1.0^{commit}`), or None.
      `tag_name()` keeps its strict behaviour (`v1.0^{}` is not a tag).
- [x] The changelog version uses that label; `--release-version` is required
      only when the ref is neither a tag nor a branch and looks like a commit
      id, so `--to refs/heads/abcdef0` writes `## [abcdef0]`.
- [x] Tests first: 3 in `tests/test_gitread.py` and 4 in `tests/test_cli.py`.

Acceptance: `--to refs/heads/main --changelog CH.md` writes
`## [main] - DATE` and `--to v1.2.0^{}` writes `## [v1.2.0] - DATE` at exit
0; a missing `refs/heads/nope` exits 2 with the file untouched.

## Phase 24: remote-tracking ref spellings write the bare branch name

Goal: `--to origin/main --changelog CH.md` (and `refs/remotes/origin/main`,
`remotes/origin/main`) wrote `## [origin/main] - DATE`, and a remote branch
with a slash wrote `## [origin/release/2.0] - DATE`, even though both name a
real remote-tracking branch.

- [x] `gitread.ref_label(repo, ref)` resolves remote-tracking spellings
      (`origin/main`, `refs/remotes/origin/main`, `remotes/origin/main` and
      peeled forms) to the branch part after the remote name (`main`,
      `release/2.0`), and returns None for a remote `HEAD` or missing ref.
      A local branch or tag of the same bare name still wins, as in
      `git rev-parse`.
- [x] The changelog heading version uses that label.
- [x] Tests first: 2 in `tests/test_gitread.py` and 2 in `tests/test_cli.py`.

Acceptance: `--to origin/main --changelog CH.md` writes `## [main] - DATE`
and `--to refs/remotes/origin/release/2.0` writes `## [release/2.0] - DATE`
at exit 0; a missing `refs/remotes/origin/nope` exits 2 with the file
untouched.

## Phase 25: refuse more than one tag on the `--to` ref

Goal: when two tags point at the `--to` commit (for example `v1.1.0` and
`v1.1.1` on the same commit), `generate --to v1.1.1` silently picked one of
them and then the tag before it as `--from`, so the notes for `v1.1.1`
repeated changes already released in `v1.1.0` (exit 0).

- [x] `gitread.previous_tag(repo, to_ref)` stops with a GitError naming the
      tags when more than one tag points at the commit `--to` resolves to,
      asking for `--from` explicitly, like the check for the previous tag.
- [x] `generate` and `check` exit 2 with that message and stdout empty.
- [x] Tests first: 1 in `tests/test_gitread.py` and 2 in `tests/test_cli.py`.

Acceptance: with `v1.1.0` and `v1.1.1` on the same commit,
`generate --to v1.1.1` exits 2 naming both tags and `--from`;
`generate --to v1.1.1 --from v1.0.0` still exits 0.

## Phase 26: refuse explicit empty path flags

Goal: `generate --changelog ""` and `--output ""` were treated as omitted
and printed the notes to stdout at exit 0; `--config ""` silently skipped
the config file, and `--repo ""` silently used the current directory.

- [x] `cli._empty_path_problem(args)` refuses an explicitly empty `--repo`,
      `--config`, `--output` or `--changelog` with exit 2 naming the flag;
      `generate` and `check` both use it.
- [x] Tests first: 5 in `tests/test_cli.py` (`--changelog`, `--output`,
      `--config`, `--repo` on `generate`, `--config` on `check`).

Acceptance: each of the four empty flags exits 2 with the flag named and
stdout empty; normal runs and `--help` still exit 0.
