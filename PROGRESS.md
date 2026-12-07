# PROGRESS — changelogforge builder shift, 2026-12-07

## Done this shift

Phase 8: a `.changelogforge.toml` that would put two kinds of change in one
section is now refused instead of silently merged.

Before, `_sections` in `changelogforge/config.py` built the section list with
no checks, so:

- `feat = "Changes"` and `fix = "Changes"` produced one `## Changes` heading
  mixing features and fixes;
- a section titled `Breaking Changes` absorbed the breaking commits that
  `render.py` writes under the same heading (`BREAKING_TITLE`);
- `other_title` could repeat a section title or be `Breaking Changes`;
- section type names were not lowercased, so `Feat = "Features"` never matched
  a `feat` commit and every feature fell into `other_title`.

After: each of those exits 2 with one stderr line naming the types and the
title; type names are lowercased before matching.

### Diff (commit `c26309d`, local only — push was refused this shift)

```diff
diff --git a/changelogforge/config.py b/changelogforge/config.py
@@ -20,7 +20,7 @@ def _toml_reader() -> Any:
 tomllib = _toml_reader()
 
-from .render import OTHER_TITLE, TYPE_SECTIONS
+from .render import BREAKING_TITLE, OTHER_TITLE, TYPE_SECTIONS
@@ -55,10 +55,34 @@ def _sections(raw: object, path: Path) -> tuple[tuple[str, str], ...]:
     sections: list[tuple[str, str]] = []
+    by_type: dict[str, str] = {}
+    by_title: dict[str, str] = {}
     for name, title in raw.items():
         if not isinstance(title, str) or not title.strip():
             raise ConfigError(f"{path}: section title for {name!r} must be a non-empty string")
-        sections.append((name.strip(), title.strip()))
+        commit_type = name.strip().lower()
+        if not commit_type:
+            raise ConfigError(f"{path}: [sections] has an entry with a blank commit type")
+        title = title.strip()
+        if commit_type in by_type:
+            raise ConfigError(
+                f"{path}: commit type {commit_type!r} is listed twice "
+                f"(once as {by_type[commit_type]!r}); give each type a single title"
+            )
+        if title == BREAKING_TITLE:
+            raise ConfigError(
+                f"{path}: {title!r} is written by changelogforge itself for breaking "
+                f"commits; rename the {commit_type!r} section"
+            )
+        if title in by_title:
+            raise ConfigError(
+                f"{path}: commit types {by_title[title]!r} and {commit_type!r} share "
+                f"the title {title!r}; their commits would be merged into one section. "
+                "Give each type its own title"
+            )
+        by_type[commit_type] = title
+        by_title[title] = commit_type
+        sections.append((commit_type, title))
     return tuple(sections) or TYPE_SECTIONS
@@ -101,11 +125,24 @@ def load_config(repo: Path, explicit: Path | None = None) -> Config:
     other_title = data.get("other_title", OTHER_TITLE)
     if not isinstance(other_title, str) or not other_title.strip():
         raise ConfigError(f"{path}: other_title must be a non-empty string")
+    other_title = other_title.strip()
+    if other_title == BREAKING_TITLE:
+        raise ConfigError(
+            f"{path}: {other_title!r} is written by changelogforge itself; "
+            "pick another title for other_title"
+        )
+
+    sections = _sections(data["sections"], path) if "sections" in data else TYPE_SECTIONS
+    if other_title in {title for _, title in sections}:
+        raise ConfigError(
+            f"{path}: other_title {other_title!r} is also a section title; "
+            "untyped commits would be merged into that section. Pick another title"
+        )
 
     return Config(
-        sections=_sections(data["sections"], path) if "sections" in data else TYPE_SECTIONS,
+        sections=sections,
         ignore=_ignore(data["ignore"], path) if "ignore" in data else frozenset(),
-        other_title=other_title.strip(),
+        other_title=other_title,
         repo_url=repo_url.strip() if repo_url else None,
         source=str(path),
     )
```

`tests/test_config.py` gains 8 tests (`test_two_types_with_one_title_are_rejected`,
`test_a_section_cannot_take_the_breaking_changes_title`,
`test_a_section_cannot_take_the_other_changes_title`,
`test_other_title_cannot_collide_with_a_section`,
`test_other_title_cannot_be_breaking_changes`, `test_blank_section_type_is_rejected`,
`test_section_types_are_read_case_insensitively`,
`test_two_types_differing_only_in_case_are_rejected`). All 8 were red before the
change (8 failed, 10 passed); after it they pass.

## Checks run this shift

```
# red before the fix, in the workspace
$ python3 -m pytest tests/test_config.py -o addopts="" -q
8 failed, 10 passed in 0.22s

# green after, workspace and /tmp/cfn
$ python3 -m pytest -o addopts="" -q
153 passed in 2.07s        (workspace)
153 passed in 1.94s        (/tmp/cfn)
```

Real runs (scratch repo, tags v1.0.0..v1.1.0):

```
$ changelogforge generate --repo . --from v1.0.0 --to v1.1.0   # feat/fix share a title
changelogforge: .changelogforge.toml: commit types 'feat' and 'fix' share the title
'Changes'; their commits would be merged into one section. Give each type its own title
exit 2

$ changelogforge generate ...                                   # [sections] Feat = "Shiny"
## Shiny

- one (...)
exit 0
```

Same two cases against a wheel built from this tree in a fresh venv:
`changelogforge --help` exit 0, bad config exit 2 with the message above,
`Feat = "Shiny"` renders `## Shiny`.

## State

- Branch `feat/changelog-file-maintenance`, PR #2 open and green at `6c89585`
  (CI run 47616327094: 3.10, 3.12, 3.13).
- Commit `c26309d` (code, tests, README, CHANGELOG, docs/PLAN.md) is **local
  only**: the push was refused this shift, so PR #2 does not show it yet.
- PR #1 (`feat/offline-changelog-cli`) still open; PR #2 is stacked on it.

## Next

- Push `feat/changelog-file-maintenance` and let CI run on `c26309d`.
- After that: `check --json` does not report the config problems introduced
  here (they exit 2 before `--json` is considered) — decide whether config
  errors should also have a JSON form. Otherwise the PLAN phases 1–8 are done;
  the next useful items are the licence decision and `docs/PLAN.md` reuse.

## Needs you

- Approve the push from `/tmp/cfn`: `git push origin feat/changelog-file-maintenance`.
- Reviewer: merge PR #1, then PR #2 — the builder never merges.
- Decide the licence: no `LICENSE` file and no `license` field in `pyproject.toml`.
