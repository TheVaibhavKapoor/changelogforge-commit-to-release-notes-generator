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
- 2026-11-30: bug found and fixed on the PR #2 branch: `insert_release()`
  wrote the release **above** a leading `## [Unreleased]` section, because the
  insert point was simply the first `## ` heading. Unreleased work would land
  under a released version — and this repo's own `CHANGELOG.md` has one.
  - `changelogforge/changelog.py`: the insert point skips a leading unreleased
    section (bracketed or not) and lands on the next release heading, or at the
    end of the file when there is none.
  - Tests first: 4 new cases in `tests/test_changelog.py` (both spellings,
    `###` subsections inside Unreleased, unreleased-only file); they failed
    before the change and pass after. README documents the behaviour.
  - Proof: `python3 -m pytest -o addopts="" -q` -> 105 passed (was 101); real
    CLI on a scratch repo kept `## [Unreleased]` on top and inserted
    `## [v1.1.0]` below it (exit 0), and the rerun still refused the duplicate
    (exit 1, naming line 7).
  - Commit `e638925` is committed in the clone but **not pushed**: the push
    needs the owner's approval. Exact step in "Needs you".

## In progress

- PR #2 (`feat/changelog-file-maintenance`) is open and mergeable; remote head
  `34d8c52` is CI green (run 46365345778, 3.10/3.12/3.13). Local commit
  `e638925` (Unreleased fix + tests + README) sits on top of it and is waiting
  for a push.
- PR #1 (`feat/offline-changelog-cli`, head `1f770d1`) is open, mergeable,
  CI green (run 46364932215). Merge PR #1 first, then PR #2.
- Both PRs had no unresolved review thread when re-checked on 2026-11-30: the
  PR #1 review (`66b1541`) asked for the 3.10 `tomllib` failure and the
  control-character message, both fixed and green since; no other findings.
  There are no open issues.

## Next

- Wait for the daily reviewer on PR #1, then PR #2 (in that order — #2 is
  stacked on #1 and its diff grows if #1 changes).
- After both merge, the next useful work is Phase 4 ideas from the README
  Limits: a `--check-only` mode for `--changelog`, or link comparison URLs
  (would need a plan entry first, since `docs/PLAN.md` ends at Phase 3).
  The Unreleased-ordering half of that first idea is now done (`e638925`),
  but "verifiable unreleased handling" is not complete: writing *into*
  `## [Unreleased]` is still not supported.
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
  reorders or rewrites existing sections, and never creates the file. A leading
  `## [Unreleased]` (or `## Unreleased`) section is the one place treated
  specially: it stays at the top and the release goes below it.
- Phase 3 went on a stacked branch rather than into PR #1 so each PR stays
  reviewable; the builder never merges either one.
- No AI/LLM pass and no paid API anywhere in the tool.

## Needs you

- Push the Unreleased fix to PR #2's branch (the commit is made, the push was
  not approved):
  `cd /tmp/cfn && GH_TOKEN="$GITHUB_TOKEN" git push origin feat/changelog-file-maintenance`
- Review and merge PR #1, then PR #2 (merging is the daily reviewer's job; the
  builder never merges). PR #2's merge waits for the push above.
- Decide the licence: `pyproject.toml` has no `license` field and the repo has
  no `LICENSE` file (reviewer's non-blocking note). The owner's call.
