# changelogforge

Turn the git history between two refs into release notes.

`changelogforge` reads `git log FROM..TO` in a local repository, groups commits
by [Conventional Commits](https://www.conventionalcommits.org/) type and writes
markdown or JSON. It runs offline: no API key, no hosted service, no AI call.
Git is the only requirement.

## Install

```bash
python -m pip install -e .
```

This installs the `changelogforge` command (Python 3.10+, no runtime
dependencies). The package is not published to PyPI.

## Use

```bash
changelogforge generate --from v1.0.0 --to v1.1.0
```

```markdown
# Release notes: v1.1.0

## Breaking Changes

- rename --tag to --from (28c4396)
  - scripts using --tag must switch to --from

## Features

- **cli**: add --json flag (#14) (063135d)

## Bug Fixes

- handle empty repo gracefully (4937d86)

## Performance

- cache tag lookups (267a6c6)

## Documentation

- describe exit codes (a29eeee)

## Other Changes

- random tidy up (c95bcc3)
```

The output above is a real run of the command on a test repository.

### Options for `generate`

| Flag | Meaning |
| --- | --- |
| `--repo PATH` | repository to read (default: `.`) |
| `--from REF` | start ref, excluded from the notes (default: the newest tag before `--to`) |
| `--to REF` | end ref, included in the notes (default: `HEAD`) |
| `-o`, `--output FILE` | write to a file instead of stdout; nothing is printed on success |
| `--json` | emit JSON instead of markdown |
| `--repo-url URL` | base URL used to link commit SHAs, e.g. `https://github.com/acme/app`; overrides the config file. A value with a space or line break is refused with exit code 2; `(`, `)`, `[`, `]`, `<`, `>` and `\` in the URL are percent-encoded in the link so it cannot break; an existing `%` sequence, even `%zz`, is left as it is |
| `--include-merges` | include merge commits (skipped by default) |
| `--config FILE` | use this config file instead of `.changelogforge.toml` in the repository root |
| `--changelog FILE` | insert the release into this existing `CHANGELOG.md`; cannot be combined with `--output` or `--json` |
| `--release-version VERSION` | heading version for `--changelog` (default: the bare `--to` tag or branch name for `v1.0`, `refs/tags/v1.0`, `refs/heads/main`, `heads/main`, a remote-tracking ref such as `origin/main` or `refs/remotes/origin/main` (the branch part), and a peeled tag such as `v1.0^{}`, else the `--to` ref); a `[...]`-wrapped value is unwrapped, one line only |
| `--date YYYY-MM-DD` | release date for the `--changelog` heading (default: today, UTC) |
| `--dry-run` | with `--changelog`: print exactly the bytes a write would store — leading BOM and line endings included — and write nothing |
| `--unreleased` | with `--changelog`: rewrite the `[Unreleased]` section from the newest tag to `--to` instead of adding a release |

A flag given an explicit empty value (`--release-version ""`, `--date ""`,
`--repo-url ""`, `--from ""`, `--changelog ""`, `--output ""`, `--config ""`,
`--repo ""`) is an error with exit code 2, not treated as if the flag were
left out. `--config ""` and `--repo ""` are refused by `check` too.

`REF` is anything git resolves, so `v1.0.0`, `HEAD`, `main~3` or a SHA all work.
`--to` defaults to `HEAD`, so `changelogforge generate` writes the notes for
everything since the newest tag:

```text
$ changelogforge generate
# Release notes: HEAD

## Features

- add json output (6bfb291)
```

When `--from` is left out it is the newest tag before `--to`. If no tag is
reachable, or more than one tag points at that release or at the `--to` ref
itself, the run stops with exit code 2 and names the tags, so pass `--from`
yourself.

### Settings: `.changelogforge.toml`

Put a `.changelogforge.toml` in the repository root (or pass `--config FILE`)
to rename and reorder sections, drop commit types, and set the commit link
base:

```toml
repo_url = "https://github.com/acme/app"
ignore = ["chore"]
other_title = "Everything Else"   # optional, defaults to "Other Changes"

[sections]
feat = "New Features"
fix = "Fixes"
```

- The config file is read as UTF-8. A file that is not valid UTF-8 is refused
  with exit code 2, naming the file and byte; save it as UTF-8 and retry.
  `--config` pointing at a directory is refused the same way.
- Section order is the order of the keys in `[sections]`; a type left out of
  the file falls into `other_title` (and `check` flags it).
- Section type names are read case-insensitively (`Feat` and `feat` both mean
  `feat`) and matched against the lowercased type of the commit. `ignore`
  entries are matched the same way, so `ignore = ["Chore"]` drops `chore`
  commits too.
- `ignore` types are omitted from the notes, except a breaking change, which
  is always listed under Breaking Changes.
- Unknown keys, a section title that is not a non-empty string, and `ignore`
  that is not a list of strings or contains a blank entry are rejected with
  exit code 2 and the file name on stderr. A repository without the file
  simply uses the defaults.
- A section title and `other_title` must be one line: a line break or another
  control character inside one would start a heading of its own, so a section
  could plant `## [9.9.9] - 2026-12-31` in the changelog and the duplicate
  check would then treat 9.9.9 as released. `repo_url`, in the file or as
  `--repo-url`, must be one URL without spaces or line breaks, because a
  space or a break ends the markdown link and the rest of the value lands in
  the file as text. Each of these is rejected with exit code 2 and the file
  name on stderr before anything is read or written.
- Two types cannot share a section title, a section cannot be titled
  `Breaking Changes` (changelogforge writes that one for breaking commits),
  `other_title` cannot be `Breaking Changes` or repeat a section title, and a
  type may not be listed twice (also when the two spellings differ only in
  case). Each of these would merge two groups into one section; they are
  rejected with exit code 2 and a message naming both sides.
- A config file needs Python 3.11+ for `tomllib`, or the `tomli` package on
  3.10 (the `dev` extra installs it).

### Checking commit messages in CI

```bash
changelogforge check --from v1.0.0 --to HEAD
```

Lists commits that are not a Conventional Commit of a configured type and
exits 1, so a workflow can fail before release notes are written. It takes
`--repo`, `--from`, `--to`, `--config`, `--include-merges` and `--json` like
`generate`.

```text
$ changelogforge check --from v1.0.0 --to HEAD
changelogforge: 1 of 3 commits in v1.0.0..HEAD need a known type
fb0be17  wip stuff  [no conventional type]
```

That is a real run: with `[sections]` listing only `feat` and `fix` and
`ignore = ["chore"]`, the `wip` commit has no type, so it is the only problem
out of three commits. (The summary goes to stderr and can appear before the
rows when stdout is a pipe.) A clean range prints nothing and exits 0.

With `--json` the problems go to stdout as one JSON document and stderr stays
empty, so a workflow can parse it; the exit code is still 1 when there is a
problem and 0 when the range is clean:

```text
$ changelogforge check --from v1.0.0 --json
{
  "from": "v1.0.0",
  "to": "HEAD",
  "commit_count": 3,
  "problem_count": 1,
  "problems": [
    {
      "sha": "fb0be17cb4570907756d9f31e4188d2490ca989a",
      "short_sha": "fb0be17",
      "type": null,
      "scope": null,
      "description": "wip stuff",
      "reason": "no conventional type"
    }
  ]
}
```

`type` and `scope` are `null` when the subject has none; `reason` is
`no conventional type` or `unknown type 'docs'`.


### JSON

```bash
changelogforge generate --from v1.0.0 --to HEAD --json
```

```json
{
  "from": "v1.0.0",
  "to": "HEAD",
  "commit_count": 1,
  "sections": [
    {
      "title": "Bug Fixes",
      "entries": [
        {
          "type": "fix",
          "scope": "core",
          "description": "second",
          "breaking": false,
          "sha": "b5a0a79838736fa1cbd1a4e99bada52c13c5dfbf",
          "short_sha": "b5a0a79",
          "pr": 3,
          "author": "Demo Dev",
          "breaking_note": null
        }
      ]
    }
  ]
}
```

### Commit formats it understands

| Commit subject | Result |
| --- | --- |
| `feat(api): add health endpoint` | Features, scope `api` |
| `feat!: drop node 18` | Breaking Changes |
| `refactor: split parser` with body `BREAKING CHANGE: …` | Breaking Changes, with the note as a sub-bullet |
| `BREAKING CHANGE: drop the --legacy flag` (whole message) | Breaking Changes, the note as the bullet |
| `fix: stop crash (#123)` | Bug Fixes, PR number 123 |
| `random tidy up` | Other Changes, subject kept verbatim |

Sections are emitted in this order, and empty ones are omitted: Breaking
Changes, Features (`feat`), Bug Fixes (`fix`), Performance (`perf`),
Documentation (`docs`), Refactoring (`refactor`), Tests (`test`), Build
(`build`), CI (`ci`), Chores (`chore`), Reverts (`revert`), Other Changes
(anything else). A breaking commit is listed once, under Breaking Changes.
`.changelogforge.toml` replaces this list.

### Appending to an existing `CHANGELOG.md`

```bash
$ changelogforge generate --to v1.1.0 --changelog CHANGELOG.md --date 2026-02-03
```

That is a real run on a scratch repository. `CHANGELOG.md` went from one
release to this:

```markdown
# Changelog

All notable changes.

## [v1.1.0] - 2026-02-03

### Features

- **api**: add health endpoint (abd58cf)

### Bug Fixes

- keep empty repos working (#14) (f6de6bb)

### Performance

- cache tag lookups (5a0c44d)

## [v1.0.0] - 2026-01-05

### Features

- first release
```

- The new release goes above the older ones, below the document title; the
  sections are nested one level deeper (`###`) so the file keeps one outline.
- A leading `## [Unreleased]` section (or `## Unreleased`) keeps its place at
  the top: the release is written after it, not above it, so unreleased work
  stays where Keep a Changelog puts it. Nothing else in the file is moved.
- `--date` pins the heading date instead of using today, and
  `--release-version` pins the heading itself (needed when `--to` is `HEAD` or
  a hex commit id of 4 or more characters that is not a tag; the ref name is
  used otherwise, including a tag whose name is hex digits; a tag or branch
  named in full, remote-tracking or peeled — `refs/tags/v1.1.0`,
  `refs/heads/main`, `heads/main`, `origin/main`,
  `refs/remotes/origin/main`, `v1.1.0^{}` — uses the bare name `v1.1.0`,
  `main` or `release/2.0`, never the remote prefix). A value already
  wrapped in brackets is unwrapped, so `--release-version "[v1.1.0]"` writes
  `## [v1.1.0]` rather than `## [[v1.1.0]]`. The version must be one line: a
  newline, a stray
  bracket or a blank value exits 2 before the file is read. `Unreleased` (in
  any case, with or without brackets) is refused with exit 2 and a pointer to
  `--unreleased`: it is not a version, and a date on it would be wrong.
- A version that already has a heading is refused before anything is written:
  `changelogforge: version v1.1.0 already has a section at line 5; remove it
  first to regenerate it` and exit code 1. Brackets and a leading `v` are
  ignored when matching, so `## v1.1.0` and `## [1.1.0]` both count, and the
  heading may be indented by up to three spaces and may be either ATX
  (`## [1.1.0]`) or setext (the line underlined with `---`), as Markdown allows.
- `--dry-run` writes nothing and prints the whole file it would produce, with
  `changelogforge: dry run, CHANGELOG.md was not written` on stderr.
- A range with no user-facing changes leaves the file untouched and exits 0.
  An empty or missing `# Changelog` title is added when needed (a `#` line
  inside a fenced block does not count as one, and a custom title such as
  `# Release history` is kept); the file must already exist — a missing path
  exits 2 with `does not exist`, a directory exits 2 with `is a directory`.
- The new file is built beside the old one and renamed into place, so a write
  that fails part way (full disk, a crash, Ctrl-C) leaves the old changelog
  exactly as it was instead of truncating it.

### Keeping `[Unreleased]` in sync

```bash
$ changelogforge generate --changelog CHANGELOG.md --unreleased
```

That rewrites the body of the `[Unreleased]` section from the newest tag to
`HEAD`, and adds the section above the newest release if the file has none.
This is a real run on a scratch repository whose section held a stale note:

```markdown
# Changelog

## [Unreleased]

### Features

- **api**: add health endpoint (0947796)

### Bug Fixes

- keep empty repos working (#14) (1e86bcf)

## [v1.0.0] - 2026-01-05

### Features

- first release
```

- Running it again on the same history leaves the file byte-identical, so it is
  safe in a CI job or a pre-commit hook.
- Only the `[Unreleased]` body is replaced. Every other section is untouched,
  and nested `###` subsections under it are replaced rather than appended, so
  the section cannot grow duplicates.
- The heading keeps the spelling the file already uses (`## Unreleased` stays
  as it is); a file with no section gets `## [Unreleased]` above its newest
  release, and a file with no title gets `# Changelog`. CRLF files stay CRLF.
- `--release-version` and `--date` are refused here (there is no heading date),
  and `--unreleased` without `--changelog` exits 2.
- `--dry-run` prints the whole file and writes nothing; a range with no
  user-facing changes leaves the file alone and says so on stderr.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | release notes written, changelog updated or left alone, or `check` found nothing to report |
| 1 | output file could not be written, the version is already in the changelog, or `check` found commits without a known type |
| 2 | bad arguments, bad config, unknown ref, or not a git repository |

Errors go to stderr; stdout stays empty so the output can be piped.

## Limits

- Only Conventional Commits get a real section; everything else is "Other
  Changes". There is no guessing and no AI rewriting.
- A `BREAKING CHANGE:` note keeps its wrapped lines: text on the following
  lines joins it until the next commit-footer token (`Refs: #12`) or a blank
  line. A note written as several paragraphs therefore keeps only the first
  paragraph, and its lines are joined with single spaces.
- Merge commits are skipped by default, so a merge-only history yields
  "No changes" unless `--include-merges` is passed.
- It only inserts into a `CHANGELOG.md`: existing sections are never
  reordered, merged or rewritten, and the file must already exist. There is no
  link to compare-view diffs.
- An existing release is recognised by the version its heading names, whatever
  follows it: `## [1.1.0]`, `## v1.1.0 - 2024-01-02`,
  `## [1.1.0](compare-url) (2024-01-02)` and `## 1.1.0 (2024-01-02)` all mean
  the same version, and a second section for it is refused. A heading
  indented by up to three spaces is still a heading; four spaces or a tab
  make the line code, so it is read as text and left alone. A setext heading
  (`[1.1.0]` underlined with `---`, or a title underlined with `===`) names
  the same version and title as its ATX form.
- The changelog is read as UTF-8. A file that is not valid UTF-8 is refused
  with exit 1 and left untouched, and a leading UTF-8 BOM is kept as it was.
  `--dry-run` writes the same bytes to stdout, so redirecting it over the file
  gives byte-identical content.
- A file whose title is followed by an intro paragraph keeps that paragraph
  with the title; the new section goes below it, never between the two.
- A `##` line inside a fenced code block (``` or `~~~`, closed on the same
  character with at least as many of them) is an example, not a release: it
  neither blocks a release of that version nor becomes an insertion point or
  the end of a section. An unclosed fence runs to the end of the file, so
  headings after it are text; a line indented four spaces or with a tab is
  code, so its `##` line does not read as a heading.
- Control characters (`\x00`–`\x1f`) other than tab and newline are stripped
  from a commit message before rendering, so a message that contains one cannot
  break the reader or the markdown output. A control character sitting between
  two words becomes a space, and the text after it is kept rather than cut off.
- A section title, `other_title` and `repo_url` are refused when they cannot
  be written safely: a title must be one line, and `repo_url` (also as
  `--repo-url`) must be one URL without spaces or line breaks. Only a text
  value can break the markdown; everything else in the config is checked as
  before.
- `--changelog` and `--output` write through a temporary file in the same
  directory and rename it into place. A full disk, a crash or Ctrl-C during the
  write therefore leaves the old file exactly as it was, with no `.tmp` file
  left behind. The replacement keeps the permissions of the file it replaces;
  a new `--output` file gets the normal `0o666` minus the umask. A symlinked
  `CHANGELOG.md` keeps its link, and the file it points at is the one replaced.

`docs/PLAN.md` lists what comes next.

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

The `dev` extra installs pytest; the package itself has no runtime
dependencies. Tests create temporary git repositories and run the real CLI, so
they need git on PATH. CI runs the suite on Python 3.10, 3.12 and 3.13.
