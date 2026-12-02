# PROGRESS

Handoff log for the changelogforge builder shifts. Repository:
`TheVaibhavKapoor/changelogforge-commit-to-release-notes-generator`.
The builder never merges; PRs wait for the changelogforge daily reviewer.

This workspace is a copy of the project (real source files, not a note about
them). Commits are made in the local clone of the repository; **pushing is
refused for this shift**, so the two commits below exist only locally and are
not on GitHub yet. Until they are pushed, the copy of the same files in this
workspace is the reviewable state.

## Done

- 2026-11-28: Phase 1 (offline CLI over a tag range) — PR #1, open.
- 2026-11-29: `_clean` test + README Limits note — `e538223` on PR #1.
- 2026-11-30: Phase 3 (`--changelog`, duplicate refusal, `--dry-run`,
  previous-tag discovery) — PR #2, open; leading `## [Unreleased]` fix —
  `e638925`, `47b0d90`.
- 2026-12-01: Phase 4 — `--to` defaults to `HEAD`, `check --json` — now
  committed as `29e3832` (local only).
- 2026-12-02 (this shift): the `\x1f` data-loss bug from PR #1 review item 3
  and PR #2 review item "inherited from base" is fixed — `5854944` (local only).
  Three new tests; one existing weak test kept and strengthened by them.

## Proof

Red first, with the three tests added and `gitread.py` unchanged:

```text
$ python3 -m pytest tests/test_gitread.py -q
E  AssertionError: assert 'feat: alpha' == 'feat: alpha omega keeps going'
E  AssertionError: assert 'first line still here' in 'first linestill here\n\nBREAKING CHANGE: separator gone'
2 failed, 21 passed
```

Real CLI run on a temporary repo whose commit subject is
`feat: alpha\x1fomega keeps going`:

```text
# before
## Features
- alpha (14627f8)

# after
## Features
- alpha omega keeps going (14627f8)
```

Green after:

```text
$ python3 -m pytest -o addopts="" -q
115 passed in 2.77s
```

Packed install, from a wheel built in this tree:

```text
$ python3 -m pip wheel -q --no-deps -w /tmp/dist .
$ python3 -m venv /tmp/v && /tmp/v/bin/pip install -q /tmp/dist/changelogforge-0.1.0-py3-none-any.whl
$ /tmp/v/bin/changelogforge --version
changelogforge 0.1.0
$ /tmp/v/bin/changelogforge generate --repo /tmp/sepcheck --from v0.9.0
# Release notes: HEAD

## Features

- alpha omega keeps going (14627f8)
```

## The fix (`5854944`, in `changelogforge/gitread.py`)

```diff
 LOG_FIELDS = (
     ("sha", "%H"),
     ("short_sha", "%h"),
     ("parents", "%P"),
-    ("subject", "%s"),
     ("author", "%an"),
     ("date", "%aI"),
-    ("body", "%b"),
+    ("message", "%B"),
 )
 _CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f]")
+_CONTROL_BETWEEN_WORDS = re.compile(r"(?<=\S)[\x00-\x08\x0b-\x1f](?=\S)")

 def _clean(text: str) -> str:
+    text = _CONTROL_BETWEEN_WORDS.sub(" ", text)
     return _CONTROL.sub("", text)

+def _split_message(message: str) -> tuple[str, str]:
+    lines = message.strip("\n").split("\n")
+    end = 0
+    while end < len(lines) and lines[end].strip():
+        end += 1
+    subject = " ".join(line.strip() for line in lines[:end])
+    body = "\n".join(lines[end:]).strip("\n")
+    return subject, body
+
 def read_history(...):
-        subject = _clean(record_fields["subject"]).strip()
-        body = _clean(record_fields["body"]).strip()
+        subject, body = _split_message(_clean(record_fields["message"]))
```

Why: a `%s` in the middle of the record made a `\x1f` in a subject shift
author/date/body and drop the rest of the subject. The message is now the last
field (so a separator inside it stays inside it) and is cleaned before subject
and body are split apart, which reproduces git's own `%s` / `%b` (first
paragraph joined with spaces, body after it).

## In progress

Nothing half-written. The tree matches the two local commits:

```text
$ git log --oneline -4
5854944 fix(gitread): keep the text after a control character in a commit message
29e3832 feat(cli): default --to to HEAD and add check --json
47b0d90 docs: record the Unreleased fix in the changelog and handoff notes
e638925 fix(changelog): insert under a leading Unreleased section
```

## Next

1. Push `feat/changelog-file-maintenance` (needs a person: approval). That adds
   `e638925`, `47b0d90`, `29e3832`, `5854944` to PR #2 and lets CI run on
   Python 3.10/3.12/3.13.
2. After PR #1 and #2 are reviewed and merged, Phase 5 candidate from
   `docs/PLAN.md`: nothing scheduled yet — the next useful item is a
   `--unreleased` mode, which the README currently lists under Limits as absent.
3. Remaining PR #2 review nit still open: duplicate detection matches
   `## [1.1.0]` and `## v1.1.0`, but not a heading with a trailing comparison
   link (`## [1.1.0] - 2026-01-01 ([diff](...))`) — the `- date` tail is
   allowed, so verify against a real file before calling it a bug.

## Decisions

- Fix location: `gitread.py`, not a post-processing filter in `render.py` —
  the reader is where data was being lost.
- `%B` + own split over `%s`/`%b`: keeps exactly git's semantics for normal
  messages (a wrapped first paragraph still joins with spaces, pinned by
  `test_a_wrapped_subject_is_joined_the_way_git_reports_it`) and makes a
  separator inside a message harmless.
- A control character between two words becomes a space, elsewhere it is
  removed — keeps `alphaomega` from becoming one word, keeps the existing
  `_clean` test passing.
- Two commits this shift (`29e3832`, `5854944`): one finishes Phase 4, one
  fixes the bug. Well under the 8/day limit.

## Needs you

- Approve the push: `cd /tmp/cfn && git push origin feat/changelog-file-maintenance`.
- Review and merge PR #1, then PR #2 (reviewer's job, not the builder's).
- Decide the licence: no `LICENSE` file and no `license` field in
  `pyproject.toml`.
