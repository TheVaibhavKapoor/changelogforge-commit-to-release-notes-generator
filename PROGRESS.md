# PROGRESS — changelogforge builder shift, 2026-12-08

## Done this shift

Phase 9: two ways the tool silently dropped or split text the user typed.

1. A `BREAKING CHANGE:` note lost every line after the first. `_breaking_note`
   used a single regex search over the body, so a wrapped note rendered as
   `- clients must send v2` and the rest vanished from the release notes.
2. `--release-version` was written into `## [...]` unchecked. `--release-version
   "[0.2.0]"` produced `## [[0.2.0]]`, and a value containing a newline wrote a
   second, fake `## [9.9.9] - ...` release heading into `CHANGELOG.md` with exit
   0. After that the duplicate check believed 9.9.9 had been released.

After: the note keeps its wrapped lines (joined with single spaces) until the
next commit-footer token (`Refs: #12`) or a blank line; a release version with a
newline, a control character, a stray bracket or nothing in it exits 2 with one
stderr line and the file byte-identical; a `[...]`-wrapped value is unwrapped.

### Diff (commits `1e14275`, `ea0abad`)

```diff
--- a/changelogforge/commits.py
+++ b/changelogforge/commits.py
-BREAKING_FOOTER_RE = re.compile(r"^BREAKING[ -]CHANGE:\s*(?P<note>.*)$", re.IGNORECASE | re.MULTILINE)
+BREAKING_FOOTER_RE = re.compile(r"^BREAKING[ -]CHANGE:[ \t]*(?P<note>.*)$", re.IGNORECASE)
+FOOTER_TOKEN_RE = re.compile(r"^[A-Za-z][A-Za-z-]*(?::[ \t]| #)")
 
 def _breaking_note(body: str) -> str | None:
-    match = BREAKING_FOOTER_RE.search(body or "")
-    if not match:
-        return None
-    return match.group("note").strip() or None
+    lines = (body or "").splitlines()
+    for index, line in enumerate(lines):
+        match = BREAKING_FOOTER_RE.match(line)
+        if not match:
+            continue
+        parts = [match.group("note").strip()]
+        for follow in lines[index + 1 :]:
+            text = follow.strip()
+            if not text or FOOTER_TOKEN_RE.match(text):
+                break
+            parts.append(text)
+        note = " ".join(part for part in parts if part)
+        return note or None
+    return None

--- a/changelogforge/cli.py
+++ b/changelogforge/cli.py
         try:
             version = _heading_version(version)
         except ValueError as exc:
             print(f"changelogforge: {exc}", file=sys.stderr)
             return 2

+def _heading_version(value: str) -> str:
+    version = value.strip()
+    if len(version) >= 2 and version.startswith("[") and version.endswith("]"):
+        version = version[1:-1].strip()
+    if not version:
+        raise ValueError(
+            "--release-version must name a version, got an empty value; write it like v1.1.0"
+        )
+    bad = sorted({ch for ch in version if ch in "[]" or ord(ch) < 0x20 or ord(ch) == 0x7F})
+    if bad:
+        found = ", ".join(repr(ch) for ch in bad)
+        raise ValueError(
+            f"--release-version must be one line without brackets, got {value!r} "
+            f"({found}); write it like v1.1.0"
+        )
+    return version
```

### Red, then green

```
# before the fix, the 8 new tests (3 parser, 5 CLI)
2 failed, 14 passed in 0.04s            (tests/test_commits.py)
FAILED ...::test_release_version_in_brackets_is_not_doubled
FAILED ...::test_release_version_with_a_newline_is_refused
5 failed                                 (tests/test_cli.py -k "release_version or breaking_note")

# after
161 passed in 2.33s   (python3 -m pytest -o addopts="" -q, /tmp/cfn)
161 passed in 2.49s   (/vercel/sandbox/repo)
```

### Real runs

```
$ changelogforge generate --repo D --to HEAD --changelog D/CHANGELOG.md \
      --release-version "[v0.2.0]" --date 2026-12-08   # exit 0
## [v0.2.0] - 2026-12-08

### Breaking Changes

- new config format (70bfdf0)
  - the `ignore` key moved. Update .changelogforge.toml before upgrading.

$ changelogforge generate ... --release-version "$(printf '0.3.0]\n\n## [9.9.9')"
changelogforge: --release-version must be one line without brackets, got
'0.3.0]\n\n## [9.9.9' ('\n', '[', ']'); write it like v1.1.0
exit=2        # md5 of CHANGELOG.md identical before and after

$ (fresh venv) pip install . && changelogforge --help    # exit 0
$ (fresh venv) changelogforge generate --repo D --to HEAD  # exit 0, note kept
```

## State on GitHub

- Pushed this shift: `6c89585..dfb20fb` on `feat/changelog-file-maintenance`,
  head of **PR #2** (stacked on PR #1), carrying `1e14275`, `ea0abad`,
  `a6c270d`, `11a93a4` and the handoff commits. CI is green on `dfb20fb` on
  Python 3.10, 3.12 and 3.13, and PR #2 is mergeable.
- PR #2's earlier review findings (duplicate versions with links, `\x1f` in a
  subject, `[Unreleased]` insertion order) are all closed in commits already on
  the branch.
- Nothing merged; merging belongs to the daily reviewer.

## Next

- Ask the daily reviewer to re-review PR #2 at `dfb20fb` (the PR comment could
  not be posted this shift: the approval gate refused it while nobody was
  watching).
- Then PR #1, then PR #2 merge is the reviewer's call.
- Remaining plan ideas: `--unreleased` when the newest tag is also `--to`;
  multi-line `Co-authored-by` handling when `--include-merges` is off.

## Needs you

- Comment on PR #2 (or just re-review it): the shift summary could not be posted.
- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence: no `LICENSE` file and no `license` field in `pyproject.toml`.
