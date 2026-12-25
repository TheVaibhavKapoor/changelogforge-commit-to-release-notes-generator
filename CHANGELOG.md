# Changelog

## [Unreleased]

### Fixed

- Path flags passed an explicit empty value (`--changelog ""`, `--output ""`,
  `--config ""`, `--repo ""`) were treated as if omitted and silently printed
  to stdout or used the current directory instead, at exit 0. `generate` and
  `check` now exit 2 naming the flag.
- When more than one tag pointed at the `--to` ref (for example `v1.1.0` and
  `v1.1.1` on the same commit), the previous release was picked silently, so
  notes for `v1.1.1` repeated everything already released in `v1.1.0`. The
  run now exits 2 naming the tags and asking for `--from`.
- `generate --to origin/main --changelog` (and `refs/remotes/origin/main`,
  `remotes/origin/main`, `origin/release/2.0`) wrote the full remote ref
  spelling as the heading version; the branch part `main` / `release/2.0`
  is used now, and a remote `HEAD` is not treated as a branch.
- `generate --to refs/heads/main --changelog` (and `heads/main`) wrote
  `## [refs/heads/main]`, and a peeled tag such as `--to v1.1.0^{}` wrote
  `## [v1.1.0^{}]`; both now use the bare name `main` or `v1.1.0`, and a
  hex-named branch given by full ref no longer asks for `--release-version`.
- `generate --to refs/tags/v1.1.0 --changelog` wrote the full ref spelling as
  the release version (`## [refs/tags/v1.1.0]`); the bare tag name `v1.1.0`
  is used now, and a hex-named tag is still accepted in that spelling
  without `--release-version`.
- Flags passed an explicit empty value (`--release-version ""`,
  `--date ""`, `--repo-url ""`, `--from ""`) were treated as if omitted and
  silently fell back to `--to`, today's date, the config URL or the newest
  tag, at exit 0. They now exit 2 naming the flag, with the file untouched.
- A commit whose entire message is `BREAKING CHANGE: …` (no body, no blank
  line) was listed under Other Changes with the footer token as text; it is
  now Breaking Changes with the note as the bullet. `BREAKING-CHANGE: …`
  (hyphen form) is read the same way instead of as a conventional type named
  "breaking".
- `generate --to <sha> --changelog` accepted a 4–6 character commit
  abbreviation (which git resolves) and wrote it as the release version in
  `## [abc12]`; it now asks for `--release-version` like a longer SHA. A tag
  whose name is hex digits now works as the version without
  `--release-version` instead of being refused.
- A non-UTF-8 `.changelogforge.toml` (or `--config` file) exited 2 with the
  bare codec error and no file name; it now names the file and byte and says
  to save it as UTF-8. `--config` pointing at a directory now says it is a
  directory instead of "not found".
- A release or title written as a setext heading (text underlined with `---`
  or `===`) was not recognised: a duplicate release could be added and
  refreshing a setext `[Unreleased]` section dropped its underline. Setext
  headings are now read as headings.
- A `repo_url` or `--repo-url` containing `)` truncated the commit link
  there and spilled the rest of the URL into the changelog at exit 0; `(`,
  `[`, `]`, `<`, `>` and `\` are not legal in a bare destination either.
  All of them are now percent-encoded in the link.

### Added

- `[sections]` type names are case-insensitive, so `Feat` matches `feat`.
- A config that would merge two sections is refused with exit 2: types that
  share a title, a section named `Breaking Changes`, an `other_title` that
  repeats either, and one type listed twice.
- `changelogforge generate --from REF --to REF` reads a local git range and
  writes release notes as markdown or JSON, offline.
- Conventional Commit parsing: type, scope, `!` and `BREAKING CHANGE:` footers,
  trailing `(#PR)` markers.
- Grouped sections with breaking changes listed once at the top.
- `--repo`, `--output`, `--json`, `--repo-url` and `--include-merges` options;
  exit codes 0/1/2 and errors on stderr.
- GitHub Actions workflow running pytest on Python 3.10, 3.12 and 3.13.
- `.changelogforge.toml` (or `--config FILE`) sets section titles and order,
  `ignore`d commit types, `other_title` and `repo_url`; `--repo-url` wins.
- `changelogforge check --from --to` lists commits that are not a Conventional
  Commit of a configured type and exits 1; a clean range exits 0.
- `generate --changelog CHANGELOG.md` inserts the release above the older ones,
  refuses a version that is already listed, and supports `--release-version`,
  `--date` and `--dry-run`.
- `--from` is optional: the newest tag before `--to` is used, and an ambiguous
  or missing tag exits 2 with the tag names instead of guessing.
- A leading `## [Unreleased]` section keeps its place at the top; the new
  release is inserted after it.
- `--to` defaults to `HEAD`, so `changelogforge generate` alone writes the
  notes for everything since the newest tag.
- `changelogforge check --json` prints the problems as one JSON document on
  stdout with nothing on stderr, and keeps the 1/0 exit codes.
- `generate --changelog FILE --unreleased` rewrites the body of the
  `[Unreleased]` section from the newest tag to `--to`, adding the section when
  the file has none; a second run leaves the file byte-identical, and a range
  with nothing to report leaves the file alone.

### Fixed

- A release heading indented by up to three spaces (`   ## [v1.0.0]`) is now
  recognised. It is a heading in Markdown, but only column-0 `##` lines were
  scanned, so the duplicate check missed it and `--changelog` wrote a second
  section for the same version at exit 0. Four-space indented `##` lines stay
  code and are read as text.
- A changelog with no `# Changelog` title now gets one, as the README always
  claimed, instead of starting at a `##` heading; a custom title is kept and a
  `#` line inside a fenced block does not count as the title.
- `--changelog` pointing at a directory says `is a directory` instead of
  `does not exist`.
- `--release-version Unreleased` (any case) is refused with exit 2 and a
  pointer to `--unreleased`, instead of writing a dated `## [Unreleased]`
  heading that later runs would refresh without fixing the date.
- A fenced code block in `CHANGELOG.md` is no longer read as structure: a
  `## [1.0.0]` shown as an example used to block a real release 1.0.0 as a
  duplicate, a release could be inserted in the middle of the fence, and
  `--unreleased` could end the section at the example heading and replace the
  text after it. Fenced lines (``` or `~~~`) are now skipped by the release
  scan, the duplicate check and the `[Unreleased]` bounds.
- `--dry-run` printed the changelog without the leading UTF-8 BOM that the real
  write restores, so `generate --changelog CHANGELOG.md --dry-run > CHANGELOG.md`
  silently dropped it. The dry run now prints exactly the bytes a write would
  store, BOM and line endings included, as UTF-8 bytes whatever stdout's
  encoding is.
- Config text that could restructure the changelog is refused with exit 2: a
  section title or `other_title` with a line break used to write a fake
  `## [9.9.9] - 2026-12-31` heading into `CHANGELOG.md` (and the duplicate
  check then believed 9.9.9 was released), and a `repo_url` or `--repo-url`
  with a space or line break split the commit link and spilled the rest of
  the value into the file as text. Both now exit 2 with the file name and
  leave the changelog byte-identical.
- `ignore` matches a commit type in any case, like `[sections]` does:
  `ignore = ["Chore"]` used to drop nothing, so those commits still appeared
  under Other Changes and `check` flagged them as unknown types. Entries are
  now lowercased and matched against the lowercased commit type, and a blank
  entry such as `ignore = ["chore", ""]` is rejected with exit 2 instead of
  being skipped silently.
- A `BREAKING CHANGE:` note no longer stops after its first line: the wrapped
  lines below it are kept until the next commit-footer token or a blank line,
  so the release notes carry the whole note instead of half of it.
- `--release-version` is checked before the changelog is touched: a value with
  a newline, a stray bracket or nothing in it used to be written into the
  heading verbatim, so `0.2.0]` plus a newline could split it into a fake
  second release heading. Such a value now exits 2 with a message and leaves
  the file byte-identical; a `[...]`-wrapped value is unwrapped instead of
  becoming `## [[...]]`.
- A `\x1f` inside a commit subject no longer truncates the subject and pushes
  the remaining fields out of place; the whole message is read as one field and
  split into subject and body after cleaning. A control character between two
  words now reads as a space instead of joining them.
- `--changelog` keeps a CRLF file as CRLF: the file is now read and written as
  bytes instead of through universal-newline translation, which used to rewrite
  every line ending to LF.
- A release heading with a compare link or a bracketed date no longer slips
  past duplicate detection: `## [1.0.0](compare-url) (2024-01-02)` and
  `## 1.0.0 (2024-01-02)` are recognised as the version they name, so a second
  section for that version is refused instead of written.
- A `CHANGELOG.md` that is not valid UTF-8 no longer ends in a traceback: it is
  refused with one line on stderr naming the file and the byte, exit 1, and the
  file is left byte-identical.
- A leading UTF-8 BOM no longer hides the title, which made `--unreleased`
  insert the section above `# Changelog`; the BOM is kept at the start of the
  file.
- A commit message containing a field or record separator (`\x1f`, NUL) no
  longer aborts the run: control characters are stripped from the subject and
  body, and only the body is split off with the remaining separator. A title
  followed by an intro paragraph keeps that paragraph with the title, so a
  release or `[Unreleased]` section is no longer written between them.
- `--changelog` and `--output` no longer truncate the target before the new
  content is ready: the file is written to a temporary file beside it, synced
  and renamed into place. A failed write (full disk, an I/O error) now exits 1
  with the old file byte-identical and no temporary file left behind, keeps
  the permissions of the file it replaces, and follows a symlinked
  `CHANGELOG.md` instead of replacing the link with a regular file.
