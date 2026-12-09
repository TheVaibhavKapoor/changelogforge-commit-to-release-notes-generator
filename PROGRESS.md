# PROGRESS

Shift 2026-12-09. Builder only: nothing merged, nothing published.

## Done

Phase 10 on `feat/changelog-file-maintenance`, commit `80e509c`
(PR #2, head of branch). A type in `ignore` is now matched in any case,
the way `[sections]` already was; a blank entry is refused instead of
silently dropped.

Right now `ignore = ["Chore"]` drops nothing: `_ignore()` stored the entry
verbatim, commits are compared by their lowercased type, so `chore` was never
dropped, appeared under Other Changes, and `check` flagged `chore` as an
unknown type even though the user had listed it.

```
--- changelogforge/config.py ---
 def _ignore(raw: object, path: Path) -> frozenset[str]:
     if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
         raise ConfigError(f"{path}: ignore must be a list of commit type strings")
-    return frozenset(item.strip() for item in raw if item.strip())
+    types: set[str] = set()
+    for item in raw:
+        commit_type = item.strip().lower()
+        if not commit_type:
+            raise ConfigError(
+                f"{path}: ignore has a blank commit type; list the type to skip, "
+                'for example ignore = ["chore"]'
+            )
+        types.add(commit_type)
+    return frozenset(types)
```

Tests, written first (red before the change):

```
FAILED tests/test_config.py::test_ignore_types_are_read_case_insensitively
FAILED tests/test_config.py::test_ignore_entries_share_the_case_of_their_section
FAILED tests/test_config.py::test_blank_ignore_entry_is_rejected
FAILED tests/test_cli.py::test_ignored_type_is_matched_in_any_case
4 failed, 7 passed, 79 deselected
```

Green after:

```
$ python3 -m pytest -o addopts="" -q
166 passed in 3.43s
```

Real CLI run (scratch repo: `feat` at `v1.0.0`, then `chore: tidy (#7)` and
`docs: explain`, config `ignore = ["Chore", " DOCS "]`):

```
# Release notes: HEAD

No user-facing changes between `v1.0.0` and `HEAD`.
rc= 0
```

`check` over the same range exits 0 and prints nothing (both types known).
Blank entry `ignore = ["chore", "   "]`:

```
changelogforge: .changelogforge.toml: ignore has a blank commit type; list the type to skip, for example ignore = ["chore"]
rc= 2
```

Installed wheel in a fresh venv: `changelogforge --help` exit 0,
`changelogforge generate --help` exit 0, the same two end-to-end runs above
(exit 0 with the chore commit dropped, exit 2 on the blank entry).

Docs: README config bullets (case-insensitive `ignore`, blank entry rejected),
CHANGELOG under Fixed, `docs/PLAN.md` Phase 10 with acceptance.

No review findings were open: the 2026-11-30 review on `34d8c52` raised the
linked/bracketed heading duplicate, the Unreleased placement and the `\x1f`
split, and all three are fixed in later commits on this branch.

## In progress

None.

## Next

- CI on `80e509c` (PR #2) — started after this handoff was written.

## Decisions

- Lowercase `ignore` entries instead of case-folding at comparison time:
  `Config.known_types` is shared with `check`, so one normalisation keeps
  generation and validation consistent.
- A blank `ignore` entry is an error, not a no-op: it was the same silent
  ignore the case bug caused, and the config already refuses a blank section
  title.

## Needs you

- Merge PR #1, then PR #2 (builder never merges).
- Pick a licence: no `LICENSE` file and no `license` field in `pyproject.toml`.
