# PROGRESS — changelogforge builder shift, 2026-12-06

## Done this shift

Phase 7: `--changelog`, `--unreleased` and `--output` no longer truncate the
file they write. Both writers now go through a temporary file that is fsynced
and renamed into place (`_write_bytes_in_place_of` in `changelogforge/cli.py`).

Before: `Path.write_bytes` / `Path.write_text` opened the target with truncation,
so a failed or interrupted write left a half-written `CHANGELOG.md` and the run
still exited 0 when nothing raised. Nothing forced data to disk.

After:

- the old file is untouched if any step fails; the run exits 1 with
  `changelogforge: cannot write FILE: <reason>` on stderr and leaves no `.tmp`
  file behind;
- the replacement keeps the mode of the file it replaces (a `0640` changelog
  stays `0640`); a new `--output` file gets `0o666` minus the umask instead of
  the `0600` `mkstemp` default;
- a symlinked `CHANGELOG.md` keeps its link and the real file is replaced
  (the target is resolved with `os.path.realpath` before the rename).

### Diff (pushed, `18067e7`)

```diff
+def _new_file_mode() -> int:
+    """The mode plain ``open()`` would create, honouring the process umask."""
+    umask = os.umask(0)
+    os.umask(umask)
+    return 0o666 & ~umask
+
+
+def _write_bytes_in_place_of(path: Path, data: bytes) -> None:
+    """Replace ``path`` with ``data`` through a temporary file beside it.
+
+    The old file is left untouched if anything fails, and no temporary file
+    survives a failure, so an interrupted run cannot truncate a changelog.
+    """
+    target = Path(os.path.realpath(path))
+    try:
+        mode = target.stat().st_mode & 0o7777
+    except FileNotFoundError:
+        mode = _new_file_mode()
+    descriptor, name = tempfile.mkstemp(
+        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
+    )
+    temporary = Path(name)
+    try:
+        with os.fdopen(descriptor, "wb") as handle:
+            handle.write(data)
+            handle.flush()
+            os.fsync(handle.fileno())
+        os.chmod(temporary, mode)
+        os.replace(temporary, target)
+    except BaseException:
+        try:
+            temporary.unlink()
+        except FileNotFoundError:
+            pass
+        raise
+
+
 def _write_changelog_file(path: Path, text: str, *, bom: bool) -> None:
     """Write the text back byte for byte, restoring a BOM if the file had one."""
-    path.write_bytes((BOM if bom else b"") + text.encode("utf-8"))
+    _write_bytes_in_place_of(path, (BOM if bom else b"") + text.encode("utf-8"))
```

and for `--output`:

```diff
     if args.output:
         try:
-            Path(args.output).write_text(text, encoding="utf-8")
+            _write_bytes_in_place_of(Path(args.output), text.encode("utf-8"))
         except OSError as exc:
             print(f"changelogforge: cannot write {args.output}: {exc}", file=sys.stderr)
             return 1
```

### Tests written first (7 new, in `tests/test_cli.py`)

Injected `os.replace` / `os.fsync` failures, permission bits, symlink identity,
and "nothing left behind" assertions.

Red before the fix, against the previous `cli.py` (`git show HEAD:changelogforge/cli.py`):

```
tests/test_cli.py:830: AssertionError
FAILED tests/test_cli.py::test_a_failed_flush_leaves_the_changelog_untouched - assert 0 == 1
FAILED tests/test_cli.py::test_output_file_write_failure_leaves_nothing_behind - assert 0 == 1
FAILED tests/test_cli.py::test_output_file_is_left_alone_when_the_replace_fails - assert 0 == 1
plus test_changelog_write_failure_leaves_the_original_bytes
```

Green after:

```
$ python3 -m pytest -o addopts="" -q
145 passed in 1.92s
```

`145` = the `138` of the 2026-12-05 shift plus these 7.

Real runs (scratch repo, `v1.0.0` + one `fix:` commit):

```
$ changelogforge generate --repo $w --changelog $w/CHANGELOG.md --unreleased
unreleased_exit=0
md5sum 7110d31629469be24d56273b9b3d94c6  CHANGELOG.md
stat 640                  # mode preserved
$ changelogforge generate --repo $w --from v1.0.0 --output $w/notes.md
output_exit=0
stat 644                  # 0666 minus umask 022
leftover .tmp files: 0
```

Packed install in a fresh venv (`pip install .`): `changelogforge --help` exit 0
and a real `generate ... --output` exit 0.

### Pushed

The two permission tests no longer carry a `pytest.skip` guard on non-POSIX
hosts (commit `6f0398b`); the suite runs on Linux in CI, so the bit assertions
run there instead of passing without checking anything.

`git push` worked this shift (the credential helper is set per command, so no
token is stored in the clone). Branch `feat/changelog-file-maintenance` is at
`6f0398b`, PR #2 head, and CI run 47616254511 is green on 3.10 / 3.12 / 3.13.

```
18067e7 fix(cli): replace files atomically instead of truncating them
1ccf864 docs: describe the atomic write and plan Phase 7
```

The 15 earlier local commits from the 2026-12-01..05 shifts are on GitHub with
these, so nothing is stranded locally any more.

## In progress

Nothing half-finished. Working tree of the clone is clean; this workspace has
`PROGRESS.md` uncommitted by design (it is copied into the clone and committed
as the handoff).

## Next

- Reviewer: merge PR #1 (`feat/offline-changelog-cli`), then PR #2
  (`feat/changelog-file-maintenance`, stacked on #1). The builder does not merge.
- Next builder candidate: `[sections]` in `.changelogforge.toml` silently
  merges two types that share a title, and allows a section titled "Breaking
  Changes", which puts normal features under it. A `ConfigError` naming the
  duplicate would be honest; needs a decision on whether duplicates are allowed.
- If a future shift wants more: no `--version`-derived heading from a tag's
  annotation, and no `check` fix-up mode. Neither is in PLAN yet.

## Decisions

- Writes happen with `os.replace` on the resolved real path, not on the link, so
  a symlinked changelog stays a link. A cross-device rename cannot happen: the
  temporary file is created in the target's own directory.
- Permissions are copied from the replaced file rather than left to mkstemp's
  `0600`, which would have silently locked other users out of a changelog.
- Only files we already own the write for changed; `changelog.py`, `gitread.py`
  and `render.py` are untouched this shift.

## Needs you

- Merge PR #1, then PR #2 (builder never merges).
- Decide the licence: still no `LICENSE` file and no `license` field in
  `pyproject.toml`.
