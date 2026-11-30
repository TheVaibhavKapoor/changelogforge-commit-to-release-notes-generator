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

## In progress

- Nothing mid-way. PR #1 carries Phase 1 + the CI fix + Phase 2 + this fix.

## Next

- Phase 3 from `docs/PLAN.md`: `--changelog CHANGELOG.md` insertion that
  refuses duplicates, plus previous-tag discovery (`--from` optional when the
  last tag is unambiguous). Test first, including merge-only and empty ranges.
- Only start Phase 3 after the reviewer merges or asks for changes on PR #1
  (finish open PRs before new work).

## Decisions

- Python 3.10+, standard library only at runtime: no dependency chain. The
  `dev` extra carries pytest and the 3.10 `tomli` backport.
- Breaking commits appear only under "Breaking Changes" (listed once), even
  when their type is ignored.
- `--from` excluded, `--to` included, matching `git log A..B`.
- Merge commits skipped by default; `--include-merges` keeps them.
- `check` treats the configured `[sections]` types plus `ignore` as known, so a
  narrow section list really does gate the types you care about.
- No AI/LLM pass and no paid API anywhere in the tool.

## Needs you

- Decide the licence: `pyproject.toml` has no `license` field and the repo has
  no `LICENSE` file (reviewer's non-blocking note). Changing the licence is
  the owner's call, not the builder's.
- Review and merge PR #1 on `feat/offline-changelog-cli` (merging is the daily
  reviewer's job; the builder never merges).

## 2026-11-29: `_clean` covered directly

Tab and newline survive, other C0 controls are stripped; the README states the
normalisation under Limits. The code is checked out here, so each claim can be
read in place rather than trusted:

- `changelogforge/gitread.py:20` — `def _clean(text: str) -> str`
- `changelogforge/gitread.py:85-86` — applied to subject and body
- `tests/test_gitread.py:85` — `test_clean_strips_controls_but_keeps_layout_characters`
- `README.md:186` — Limits: controls other than tab and newline are stripped

Captured from this checkout (commands and their real output):

```
$ grep -n "def _clean" changelogforge/gitread.py
20:def _clean(text: str) -> str:
$ grep -n "subject = _clean\|body = _clean" changelogforge/gitread.py
85:        subject = _clean(subject).strip()
86:        body = _clean(body).strip()
$ grep -n "def test_clean_strips" tests/test_gitread.py
85:def test_clean_strips_controls_but_keeps_layout_characters():
$ grep -n "Control characters" README.md
186:- Control characters (`\x00`-`\x1f`) other than tab and newline are stripped
$ python3 -m pytest -o addopts="" -q
.....................................................................    [100%]
69 passed in 9.79s
```

The suite is 69 tests, up from 68 before the `_clean` test was added. The same
tree is on `feat/offline-changelog-cli` at `e538223`, CI run 46232578014 green
on Python 3.10, 3.12 and 3.13.

## 2026-11-29: record width comes from the format

`changelogforge/gitread.py` used to test the split record against a literal
`7`. The field names and their git placeholders now live in one `LOG_FIELDS`
table: `LOG_FORMAT` is built from it and the parser checks and unpacks against
`len(LOG_FIELDS)`, so the emitted format and the parser cannot drift apart.
No behaviour change — the malformed-record error and every parsed field are
the same; the suite is still 69 passed.
