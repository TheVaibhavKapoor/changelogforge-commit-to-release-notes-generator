# changelogforge

Turn the git history between two refs into release notes.

`changelogforge` reads `git log FROM..TO` in a local repository, groups commits
by [Conventional Commits](https://www.conventionalcommits.org/) type and writes
markdown or JSON. It runs offline: no API key, no hosted service, no AI call.
Git is the only requirement.

## Install

```bash
python -m pip install -e .
```

This installs the `changelogforge` command (Python 3.10+, no runtime
dependencies). The package is not published to PyPI.

## Use

```bash
changelogforge generate --from v1.0.0 --to v1.1.0
```

```markdown
# Release notes: v1.1.0

## Breaking Changes

- rename --tag to --from (28c4396)
  - scripts using --tag must switch to --from

## Features

- **cli**: add --json flag (#14) (063135d)

## Bug Fixes

- handle empty repo gracefully (4937d86)

## Performance

- cache tag lookups (267a6c6)

## Documentation

- describe exit codes (a29eeee)

## Other Changes

- random tidy up (c95bcc3)
```

The output above is a real run of the command on a test repository.

### Options for `generate`

| Flag | Meaning |
| --- | --- |
| `--repo PATH` | repository to read (default: `.`) |
| `--from REF` | start ref, excluded from the notes (required) |
| `--to REF` | end ref, included in the notes (required) |
| `-o`, `--output FILE` | write to a file instead of stdout; nothing is printed on success |
| `--json` | emit JSON instead of markdown |
| `--repo-url URL` | base URL used to link commit SHAs, e.g. `https://github.com/acme/app` |
| `--include-merges` | include merge commits (skipped by default) |

`REF` is anything git resolves, so `v1.0.0`, `HEAD`, `main~3` or a SHA all work.

### JSON

```bash
changelogforge generate --from v1.0.0 --to HEAD --json
```

```json
{
  "from": "v1.0.0",
  "to": "HEAD",
  "commit_count": 1,
  "sections": [
    {
      "title": "Bug Fixes",
      "entries": [
        {
          "type": "fix",
          "scope": "core",
          "description": "second",
          "breaking": false,
          "sha": "b5a0a79838736fa1cbd1a4e99bada52c13c5dfbf",
          "short_sha": "b5a0a79",
          "pr": 3,
          "author": "Demo Dev",
          "breaking_note": null
        }
      ]
    }
  ]
}
```

### Commit formats it understands

| Commit subject | Result |
| --- | --- |
| `feat(api): add health endpoint` | Features, scope `api` |
| `feat!: drop node 18` | Breaking Changes |
| `refactor: split parser` with body `BREAKING CHANGE: …` | Breaking Changes, with the note as a sub-bullet |
| `fix: stop crash (#123)` | Bug Fixes, PR number 123 |
| `random tidy up` | Other Changes, subject kept verbatim |

Sections are emitted in this order, and empty ones are omitted: Breaking
Changes, Features (`feat`), Bug Fixes (`fix`), Performance (`perf`),
Documentation (`docs`), Refactoring (`refactor`), Tests (`test`), Build
(`build`), CI (`ci`), Chores (`chore`), Reverts (`revert`), Other Changes
(anything else). A breaking commit is listed once, under Breaking Changes.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | release notes written |
| 1 | output file could not be written |
| 2 | bad arguments, unknown ref, or not a git repository |

Errors go to stderr; stdout stays empty so the output can be piped.

## Limits

- Only Conventional Commits get a real section; everything else is "Other
  Changes". There is no guessing and no AI rewriting.
- Merge commits are skipped by default, so a merge-only history yields
  "No changes" unless `--include-merges` is passed.
- Section names and order are fixed in this version.
- It does not edit an existing `CHANGELOG.md` yet, and does not discover the
  previous tag for you: pass both refs.

`docs/PLAN.md` lists what comes next.

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

The `dev` extra installs pytest; the package itself has no runtime
dependencies. Tests create temporary git repositories and run the real CLI, so
they need git on PATH. CI runs the suite on Python 3.10, 3.12 and 3.13.
