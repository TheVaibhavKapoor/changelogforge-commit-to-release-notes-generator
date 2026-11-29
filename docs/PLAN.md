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
- Documented exit codes: 0 ok, 1 write failure or check problems, 2 bad
  arguments, bad config or bad ref.

Out of scope for now:

- Any AI/LLM rewriting of commit messages and any paid API.
- Automatic tag discovery, GitHub API lookups, publishing to PyPI.
- Editing an existing `CHANGELOG.md` (Phase 3).

## Architecture

- Language: Python 3.10+, standard library only. Reason: zero install weight
  for a CI step and no dependency supply chain.
- `changelogforge/commits.py`: pure function `parse_commit` producing a frozen
  `Commit` dataclass. No I/O, fully unit tested.
- `changelogforge/gitread.py`: the only module that shells out. Runs
  `git rev-parse --verify` to validate refs, then `git log -z` with a
  `\x1f`-separated format, with a 60s timeout, and raises `GitError` carrying
  git's own message.
- `changelogforge/render.py`: section ordering and markdown/JSON rendering.
  Breaking commits appear once, under Breaking Changes.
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

- [ ] `--changelog CHANGELOG.md` inserts `## [v1.1.0] - YYYY-MM-DD` above older releases.
- [ ] Refuse to write when the version heading already exists (idempotent reruns).
- [ ] Tests first for insertion position and duplicate refusal.

Acceptance: running twice on the same range leaves the file byte-identical.
