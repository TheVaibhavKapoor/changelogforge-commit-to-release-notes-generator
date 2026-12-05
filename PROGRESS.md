# PROGRESS — changelogforge builder shift, 2026-12-05

## Done this shift

Fixed a real duplicate-release bug in the `--changelog` path, found from the open
item at the end of the 2026-12-04 handoff (a heading with a trailing compare
link was not recognised).

Changed files (full diff below, since this repeat-run workspace is the reviewable tree):

```
diff --git a/changelogforge/changelog.py b/changelogforge/changelog.py
-_HEADING = re.compile(r"^##\s+\[?([^\]]+?)\]?(?:\s+-\s+.*)?\s*$")
+_HEADING = re.compile(r"^##\s+(.+?)\s*$")
+
+def heading_version(line: str) -> str | None:
+    """The version a ``## `` release heading names, or ``None`` for another line.
+
+    Covers the headings changelog generators write: ``## [1.1.0]``,
+    ``## v1.1.0 - 2024-01-01``, ``## [1.1.0](compare-url) (2024-01-01)`` and
+    ``## 1.1.0 (2024-01-01)``. The version is the bracketed text when the
+    heading starts with a link, otherwise the first word up to a space,
+    parenthesis or link, so a trailing date or compare link cannot hide it.
+    """
+    match = _HEADING.match(line)
+    if not match:
+        return None
+    rest = match.group(1)
+    if rest.startswith("["):
+        end = rest.find("]")
+        if end > 1:
+            return rest[1:end].strip()
+    token = re.split(r"[\s(\[]", rest, maxsplit=1)[0]
+    return token.strip() or None
+
+def _is_unreleased(line: str) -> bool:
+    version = heading_version(line)
+    return version is not None and normalize_version(version).lower() == "unreleased"
```

and in `insert_release()` the duplicate loop now uses `heading_version(line)`
instead of `_HEADING.match(line).group(1)`.

`tests/test_changelog.py` gained 5 tests first (red on the old parser, 4 failed
with `DID NOT RAISE ChangelogError`): four parametrized linked/dated headings that
must be refused, and one that a different version is still inserted above a
linked heading.

Also updated: `README.md` (Limits bullet — which headings count as an existing
release), `CHANGELOG.md` (Fixed entry), `docs/PLAN.md` (Phase 3 checked bullet).

## Proof from this shift

```
$ python3 -m pytest -o addopts="" -q
138 passed in 1.94s        # workspace
138 passed in 1.83s        # /tmp/cfn clone
```

Red before the fix: `Failed: DID NOT RAISE ChangelogError` for
`## [1.0.0](compare-url) - date` and `## [1.0.0](url) (date)`.

Real run on a temporary repo with a tagged v1.0.0 and this changelog:

```
# Changelog

## [1.0.0](https://github.com/o/r/compare/v0.9.0...v1.0.0) - 2026-01-02

- old notes
```

```
$ changelogforge generate --repo . --release-version v1.0.0 --changelog CHANGELOG.md
dup_exit=1
changelogforge: version 1.0.0 already has a section at line 3; remove it first
to regenerate it: .../CHANGELOG.md
file untouched: yes
$ changelogforge generate --to HEAD --release-version v1.1.0 --date 2026-02-03 --changelog CHANGELOG.md
new_exit=0
# Changelog

## [v1.1.0] - 2026-02-03

### Bug Fixes

- repair the thing (#12) (d9c8708)

## [1.0.0](https://github.com/o/r/compare/v0.9.0...v1.0.0) - 2026-01-02

- old notes
```

## Commits

- `6225c7b` fix(changelog): read the version a release heading names — local in
  `/tmp/cfn` on `feat/changelog-file-maintenance`.
- plus a handoff commit for this file.

Author/committer only Vaibhav Kapoor <187436582+TheVaibhavKapoor@users.noreply.github.com>.

## Not shipped

`git push origin feat/changelog-file-maintenance` was refused again this shift
(approval gate). The branch in `/tmp/cfn` is now ahead of GitHub by 19 commits,
including this fix; PR #1 (`feat/offline-changelog-cli`) and PR #2
(`feat/changelog-file-maintenance`, stacked on #1) remain open and unmerged.

## Next shift

1. Push `feat/changelog-file-maintenance` (needs approval), then confirm PR #2
   shows the newest head.
2. Then next useful work from `docs/PLAN.md`: nothing unchecked; candidates are
   (a) recognise a heading whose version is a link reference `## [1.1.0][]`,
   (b) refuse to scan lines inside fenced code blocks when looking for
   duplicate headings — not yet proven a real problem, so test it first.

## Needs you

- Approve the push of `feat/changelog-file-maintenance` to origin.
- Reviewer: merge PR #1, then PR #2 (builder never merges).
- Decide the licence: no `LICENSE` file and no `license` field in `pyproject.toml`.
