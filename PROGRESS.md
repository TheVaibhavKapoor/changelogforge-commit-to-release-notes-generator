# PROGRESS — changelogforge builder shift, 2026-12-15

Branch: `feat/changelog-file-maintenance` (PR #2, open, mergeable, not merged).
PRs open: #1 and #2 — two waiting, under the 3-PR cap. Nothing merged; the
daily reviewer merges.

## Done this shift

Phase 16, two commits on PR #2: `9029336`
(`fix: keep a repo url with a paren from cutting the commit link short`) and
`ec65217` (`docs: phase 16, safe link destinations`).
CI run 49476080604 green on 3.10, 3.12 and 3.13; PR #2 mergeable.

The bug: a `)` in the base URL ended the markdown link destination there, so the
rest of the URL and the closing paren were printed as text, at exit 0.

    $ changelogforge generate --from HEAD~1 --to HEAD --repo-url 'https://example.com/acme)app'
    - beta ([cf8558a](https://example.com/acme)app/commit/cf8558a...))

Now:

    - beta ([cf8558a](https://example.com/acme%29app/commit/cf8558a...))

- `changelogforge/render.py` — `_DESTINATION_ESCAPES` and `_link_destination()`
  percent-encode `(`, `)`, `[`, `]`, `<`, `>`, `\` in the link destination only.
  `%` is untouched, so an already-encoded URL is not encoded twice.
- Tests first: `tests/test_render.py` +10 (7 parametrised over the characters,
  the confirmed `)` truncation, the balanced-paren case, the no-double-encode
  guard) and `tests/test_cli.py` +2 — all red before the change.
- Checked with a CommonMark parser (markdown-it-py, not a dependency): on the old
  output `)` yielded `href=https://example.com/acme`; now the whole URL.

## Checks run

- `python3 -m pytest -o addopts="" -q` → 213 passed (201 before).
- Fresh venv `pip install .`, console script: `--help` exit 0; the `)` URL prints
  the encoded link, exit 0.
- Real change and non-change runs against /tmp/rp, plus `--changelog` insert.
- CI 49476080604 green on 3.10, 3.12, 3.13.

## Next

- A `repo_url` ending in `/` is stripped once only — two trailing slashes leave
  one (`rstrip` handles it, so this is fine); check instead that a `repo_url`
  with `%` + invalid escape (`%zz`) is passed through untouched (documented).
- Setext headings (`===` / `---` under a line) are not recognised; document in
  README Limits or support them.
- A tab-indented `##` heading: a tab is four columns, so it is code — pin it with
  a guard test so nobody "fixes" it later.

## Decisions

- Percent-encode rather than refuse: a URL with a paren is legal and the link
  still resolves; refusing would break a working URL. Spaces and line breaks
  stay refused (exit 2) because they change the line structure, not just the URL.
- Encode the whole set (`[`, `]`, `<`, `>`, `\`), not only the confirmed `)`: a
  bare destination that is invalid per CommonMark should not depend on the
  renderer.

## Needs you

- Merge PR #1, then PR #2 (the builder never merges).
- Pick a licence; the repository still has none.
- The two PRs have no reviewer decision yet (`reviewDecision` empty).
