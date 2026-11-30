# PROGRESS

Handoff log for the changelogforge builder shifts.

## Done

- 2026-11-28: Phase 1 of `docs/PLAN.md` implemented on branch
  `feat/offline-changelog-cli` (PR #1, open, never merged by the builder).
  - Test-first suite in `tests/` (parsing, real git repos, render, CLI,
    packaging metadata).
  - `changelogforge generate --from --to` with `--repo`, `--output`, `--json`,
    `--repo-url`, `--include-merges`; exit codes 0/1/2.
  - CI workflow `.github/workflows/ci.yml` (Python 3.10/3.12/3.13).
  - README rewritten from real command output; `docs/PLAN.md`, CHANGELOG added.
- 2026-11-29: CI 3.10 leg fixed on the same branch. `tomllib` is 3.11+, so the
  `dev` extra now pulls `tomli` on <3.11, `tests/test_packaging.py` imports
  whichever exists, and a guard test keeps the backport declared.
  Proof: run 46231759625 green on all three legs.
- 2026-11-29: Phase 2 implemented on the same branch, tests first.
  - `changelogforge/config.py`: `.changelogforge.toml` (or `--config PATH`)
    with `[sections]` order/titles, `ignore`, `other_title`, `repo_url`.
    Unknown keys, wrong value types and invalid TOML exit 2 naming the file;
    a missing implicit file means defaults.
  - Renderer takes sections/ignore/other title as parameters; a breaking
    change of an ignored type is still listed under Breaking Changes.
  - `changelogforge check --from --to`: lists commits with no conventional
    type or a type missing from the configured sections, exit 1; clean -> 0.
  - `--repo-url` still wins over the config value.
  - Proof: fresh venv `pip install -e ".[dev]"` + `python -m pytest` ->
    67 passed. CI run 46232119402 green on 3.10, 3.12, 3.13 at c7499a2.
    Manual runs on temporary tagged repos: custom "Fixes"/"New Features"
    order, ignored `chore` dropped, `check` listing two commits with exit 1,
    bad config exit 2.
- 2026-11-29: reviewer note fixed — a commit message containing `\x1f`/NUL
  used to abort with a message blaming old git. `gitread` now splits the body
  with `maxsplit` and strips control characters from subject/body; regression
  test from a real commit (`tests/test_gitread.py`). 68 tests pass locally.
- 2026-11-29: `gitread` record parser takes its field count from the
  `LOG_FIELDS` table instead of a literal `7`. Committed as `1f770d1`; pushed
  to `feat/offline-changelog-cli` on 2026-11-30. PR #1 head is now `1f770d1`,
  CI run 46364932215 green on 3.10/3.12/3.13.
- 2026-11-30: Phase 3 on branch `feat/changelog-file-maintenance`, **PR #2**
  (stacked: base is `feat/offline-changelog-cli`, so PR #1 merges first).
  - `changelogforge/changelog.py`: pure `insert_release()` puts
    `## [v1.1.0] - YYYY-MM-DD` above older releases, below the title, keeps
    CRLF files as CRLF, and refuses a version already listed (`## v1.1.0`,
    `## [1.1.0]`, `## [V1.1.0]` are the same version) with the line number.
  - `generate --changelog PATH` plus `--release-version`, `--date`,
    `--dry-run`; `--changelog` is mutually exclusive with `--output` and
    refused together with `--json`; a missing file exits 2 and is not created;
    an empty range prints "no user-facing changes" and touches nothing.
  - Sections nest as `###` under the release heading (found in a real run:
    section `##` headings collided with release `##` headings).
  - `gitread.previous_tag()`: `--from` is optional on `generate` and `check`;
    `git describe --tags --abbrev=0` + `git tag --points-at`; no tag, or two
    tags on one commit, exits 2 naming the candidates instead of guessing.
  - `refactor(config)`: TOML reader loaded via `importlib`, removing two
    `type: ignore` comments with no behaviour change.
  - Tests first: `tests/test_changelog.py` (new) + 12 CLI cases + 4
    `previous_tag` cases + a `heading_level` render case. Proof: local
    `python3 -m pytest -o addopts="" -q` -> 101 passed (was 69); fresh venv
    `pip install .` then the installed `changelogforge` binary: `--help` and
    `generate --help` list the new flags, a scratch-repo run inserted the
    section (exit 0), the second run refused it (exit 1), a bad `--from`
    exited 2 with git's message. CI run 46364950342 green on 3.10/3.12/3.13.

## In progress

- Nothing mid-way. PR #2 (`feat/changelog-file-maintenance`, head `47640e2`)
  is open, mergeable/CLEAN, CI green (run 46365231377, 3.10/3.12/3.13). Its
  head is a merge of PR #1's branch so it applies cleanly on top of PR #1.
  PR #1 (`feat/offline-changelog-cli`, head `1f770d1`) is open, mergeable,
  CI green (run 46364932215). Merge PR #1 first, then PR #2.

## Next

- Wait for the daily reviewer on PR #1, then PR #2 (in that order — #2 is
  stacked on #1 and its diff grows if #1 changes).
- After both merge, the next useful work is Phase 4 ideas from the README
  Limits: verifiable "unreleased" section handling, or a `--check-only` mode
  for `--changelog` (would need a plan entry first, since `docs/PLAN.md` ends
  at Phase 3).
- Still open from the reviewer: choose a licence (`LICENSE` file +
  `license` field in `pyproject.toml`).

## Decisions

- Python 3.10+, standard library only at runtime: no dependency chain. The
  `dev` extra carries pytest and the 3.10 `tomli` backport.
- Breaking commits appear only under "Breaking Changes" (listed once), even
  when their type is ignored.
- `--from` excluded, `--to` included, matching `git log A..B`; when `--from`
  is omitted the newest tag before `--to` is used.
- Ambiguous tag (`v1.0` and `v1.0.0` on one commit) is an error, not a guess:
  a wrong range silently produces wrong notes.
- Merge commits skipped by default; `--include-merges` keeps them.
- `check` treats the configured `[sections]` types plus `ignore` as known, so a
  narrow section list really does gate the types you care about.
- `--changelog` writes `###` sections and refuses duplicates; it never
  reorders or rewrites existing sections, and never creates the file.
- Phase 3 went on a stacked branch rather than into PR #1 so each PR stays
  reviewable; the builder never merges either one.
- No AI/LLM pass and no paid API anywhere in the tool.

## Needs you

- Review and merge PR #1, then PR #2 (merging is the daily reviewer's job; the
  builder never merges).
- Decide the licence: `pyproject.toml` has no `license` field and the repo has
  no `LICENSE` file (reviewer's non-blocking note). The owner's call.
