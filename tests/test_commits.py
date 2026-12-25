import pytest

from changelogforge.commits import parse_commit


def make(subject, body="", is_merge=False):
    return parse_commit(
        sha="0" * 40,
        short_sha="0000000",
        subject=subject,
        body=body,
        author="Test Author",
        date="2026-01-01T00:00:00+00:00",
        is_merge=is_merge,
    )


def test_plain_conventional_commit():
    commit = make("feat(api): add health endpoint")
    assert commit.type == "feat"
    assert commit.scope == "api"
    assert commit.description == "add health endpoint"
    assert commit.breaking is False
    assert commit.pr_number is None


def test_type_is_lowercased_and_scope_optional():
    commit = make("Fix: repair typo")
    assert commit.type == "fix"
    assert commit.scope is None
    assert commit.description == "repair typo"


def test_bang_marks_breaking_change():
    commit = make("feat!: drop node 18 support")
    assert commit.breaking is True
    assert commit.type == "feat"
    assert commit.description == "drop node 18 support"


def test_breaking_change_footer_marks_breaking():
    commit = make("refactor: split parser", "BREAKING CHANGE: parse_commit now takes a dataclass")
    assert commit.breaking is True


def test_breaking_change_footer_with_hyphen():
    commit = make("refactor: split parser", "Body text\n\nBREAKING-CHANGE: signature changed")
    assert commit.breaking is True


def test_non_conventional_subject_is_kept_verbatim():
    commit = make("random housekeeping")
    assert commit.type is None
    assert commit.scope is None
    assert commit.description == "random housekeeping"
    assert commit.breaking is False


def test_trailing_pr_number_is_extracted():
    commit = make("feat: add export button (#123)")
    assert commit.pr_number == 123
    assert commit.description == "add export button"


def test_pr_number_without_conventional_prefix():
    commit = make("Add export button (#7)")
    assert commit.pr_number == 7
    assert commit.description == "Add export button"


def test_pr_number_in_parentheses_mid_subject_is_ignored():
    commit = make("feat: honour (#1) markers inside text")
    assert commit.pr_number is None
    assert commit.description == "honour (#1) markers inside text"


def test_merge_commit_exposes_pull_request_number():
    commit = make("Merge pull request #42 from acme/feature-x", is_merge=True)
    assert commit.is_merge is True
    assert commit.pr_number == 42


def test_merge_commit_of_branch_without_pr_has_no_number():
    commit = make("Merge branch 'main' into feature", is_merge=True)
    assert commit.pr_number is None


def test_empty_subject_is_rejected():
    with pytest.raises(ValueError):
        make("   ")


def test_scope_with_slash_and_dash_is_preserved():
    commit = make("fix(parser/v2-preview): handle crlf")
    assert commit.scope == "parser/v2-preview"


def test_breaking_change_note_keeps_continuation_lines():
    commit = make(
        "feat!: replace the config format",
        "BREAKING CHANGE: the `ignore` key moved under `[notes]`.\n"
        "Existing files keep working until the next major release.",
    )
    assert commit.breaking_note == (
        "the `ignore` key moved under `[notes]`. "
        "Existing files keep working until the next major release."
    )


def test_breaking_change_note_stops_at_the_next_footer():
    commit = make(
        "feat!: drop the shim",
        "BREAKING CHANGE: the shim module is gone.\n"
        "Import the real module instead.\n"
        "Refs: #12",
    )
    assert commit.breaking_note == "the shim module is gone. Import the real module instead."


def test_breaking_change_note_stops_at_a_blank_line():
    commit = make(
        "feat!: rename the flag",
        "BREAKING CHANGE: --old is now --new.\n\n"
        "A later paragraph is release prose, not part of the note.",
    )
    assert commit.breaking_note == "--old is now --new."


def test_footer_only_message_is_breaking():
    # A commit whose entire message is the footer, with no blank line and no
    # body, is still an explicit breaking marker: the note becomes the entry.
    commit = make("BREAKING CHANGE: drop the --legacy flag")
    assert commit.breaking is True
    assert commit.description == "drop the --legacy flag"
    assert commit.breaking_note is None
    assert commit.type is None


def test_footer_only_message_hyphen_form_is_breaking():
    commit = make("BREAKING-CHANGE: the shim module is gone")
    assert commit.breaking is True
    assert commit.description == "the shim module is gone"


def test_conventional_subject_that_merely_mentions_the_footer_stays_non_breaking():
    # `type:` wins the subject, so this is a normal feat whose description
    # happens to contain the words.
    commit = make("feat: note BREAKING CHANGE: details in the readme")
    assert commit.breaking is False
    assert commit.description == "note BREAKING CHANGE: details in the readme"
