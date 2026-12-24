import pytest

from changelogforge.gitread import (
    _clean,
    GitError,
    is_tag,
    previous_tag,
    read_history,
    ref_label,
    rev_parse,
    tag_name,
)
from tests.conftest import commit, run_git


def test_reads_commits_between_two_tags(release_repo):
    commits = read_history(release_repo, "v1.0.0", "v1.1.0")
    subjects = [c.subject for c in commits]
    assert subjects == [
        "feat(api): add health endpoint",
        "fix: stop crash on empty input",
        "random housekeeping",
        "feat!: drop node 18 support",
    ]
    assert commits[-1].breaking is True


def test_parsed_fields_are_populated(release_repo):
    commits = read_history(release_repo, "v1.0.0", "v1.1.0")
    first = commits[0]
    assert len(first.sha) >= 7
    assert first.short_sha
    assert first.author == "Test Author"
    assert first.type == "feat"
    assert first.scope == "api"


def test_from_commit_itself_is_excluded(release_repo):
    commits = read_history(release_repo, "v1.0.0", "v1.1.0")
    assert all("initial scaffold" not in c.subject for c in commits)


def test_empty_range_returns_empty_list(release_repo):
    assert read_history(release_repo, "v1.1.0", "v1.1.0") == []


def test_head_can_be_used_as_to_ref(release_repo):
    commit(release_repo, "docs: explain flags")
    commits = read_history(release_repo, "v1.1.0", "HEAD")
    assert [c.type for c in commits] == ["docs"]


def test_merge_commits_are_skipped_by_default(repo):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    run_git(repo, "checkout", "-q", "-b", "topic")
    commit(repo, "feat: topic work", "topic.txt")
    run_git(repo, "checkout", "-q", "main")
    commit(repo, "fix: main work", "main.txt")
    run_git(repo, "merge", "--no-ff", "-m", "Merge branch 'topic'", "topic")
    assert all(not c.is_merge for c in read_history(repo, "v0.1.0", "HEAD"))
    with_merges = read_history(repo, "v0.1.0", "HEAD", include_merges=True)
    assert any(c.is_merge for c in with_merges)


def test_unknown_tag_raises_git_error(release_repo):
    with pytest.raises(GitError) as error:
        read_history(release_repo, "v9.9.9", "v1.1.0")
    assert "v9.9.9" in str(error.value)


def test_directory_that_is_not_a_git_repo_raises_git_error(tmp_path):
    with pytest.raises(GitError):
        read_history(tmp_path, "v1.0.0", "v2.0.0")


def test_rev_parse_resolves_tag_to_commit_sha(release_repo):
    sha = rev_parse(release_repo, "v1.0.0")
    assert sha == run_git(release_repo, "rev-parse", "v1.0.0^{commit}").strip()


def test_control_separator_in_a_message_does_not_break_the_reader(repo):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    run_git(repo, "commit", "--allow-empty", "-m", "fix: guard \x1f edge", "-m", "body \x1f line")
    commits = read_history(repo, "v0.1.0", "HEAD")
    assert len(commits) == 1
    assert "\x1f" not in commits[0].subject
    assert "\x1f" not in commits[0].body
    assert commits[0].type == "fix"
    assert "guard" in commits[0].subject


def test_a_separator_inside_a_subject_keeps_the_text_after_it(repo):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "feat: alpha\x1fomega keeps going")
    (single,) = read_history(repo, "v0.1.0", "HEAD")
    assert single.subject == "feat: alpha omega keeps going"
    assert single.description == "alpha omega keeps going"
    assert single.author == "Test Author"


def test_a_separator_inside_a_body_keeps_the_text_after_it(repo):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    run_git(
        repo,
        "commit",
        "--allow-empty",
        "-m",
        "fix: tighten the parser",
        "-m",
        "first line\x1fstill here\n\nBREAKING CHANGE: separator\x1fgone",
    )
    (single,) = read_history(repo, "v0.1.0", "HEAD")
    assert single.body.splitlines()[0] == "first line still here"
    assert single.breaking is True
    assert single.breaking_note == "separator gone"


def test_a_wrapped_subject_is_joined_the_way_git_reports_it(repo):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    run_git(repo, "commit", "--allow-empty", "-m", "fix: long line\nwrapped on purpose\n\nwhy it matters")
    (single,) = read_history(repo, "v0.1.0", "HEAD")
    assert single.subject == "fix: long line wrapped on purpose"
    assert single.body == "why it matters"


def test_clean_strips_controls_but_keeps_layout_characters():
    raw = "fix: tab\there\x1f and \x00nul\r\nnext line"
    assert _clean(raw) == "fix: tab\there and nul\nnext line"
    assert _clean("plain text") == "plain text"


def test_previous_tag_skips_the_tag_on_the_tip(release_repo):
    assert previous_tag(release_repo, "v1.1.0") == "v1.0.0"
    assert previous_tag(release_repo, "HEAD") == "v1.0.0"


def test_previous_tag_without_any_tag_points_at_from(repo):
    commit(repo, "feat: only commit")
    with pytest.raises(GitError) as error:
        previous_tag(repo, "HEAD")
    assert "--from" in str(error.value)


def test_previous_tag_of_the_only_tag_points_at_from(repo):
    commit(repo, "feat: only commit")
    run_git(repo, "tag", "v1.0.0")
    with pytest.raises(GitError) as error:
        previous_tag(repo, "HEAD")
    assert "--from" in str(error.value)


def test_two_tags_on_one_commit_are_ambiguous(release_repo):
    run_git(release_repo, "tag", "v1.0", "v1.0.0")
    with pytest.raises(GitError) as error:
        previous_tag(release_repo, "HEAD")
    message = str(error.value)
    assert "v1.0" in message and "v1.0.0" in message
    assert "--from" in message


def test_is_tag_true_for_a_tag(release_repo):
    assert is_tag(release_repo, "v1.1.0") is True


def test_is_tag_false_for_a_branch_or_commit_id(release_repo):
    sha = run_git(release_repo, "rev-parse", "HEAD").strip()
    assert is_tag(release_repo, "HEAD") is False
    assert is_tag(release_repo, sha) is False
    assert is_tag(release_repo, "no-such-tag") is False


def test_tag_name_accepts_the_bare_and_full_ref_spellings(release_repo):
    assert tag_name(release_repo, "v1.1.0") == "v1.1.0"
    assert tag_name(release_repo, "refs/tags/v1.1.0") == "v1.1.0"


def test_tag_name_accepts_an_annotated_tag(release_repo):
    commit(release_repo, "feat: annotated")
    run_git(release_repo, "tag", "-a", "v2.0.0", "-m", "release two")
    assert tag_name(release_repo, "refs/tags/v2.0.0") == "v2.0.0"


def test_tag_name_is_none_for_non_tags_and_non_exact_refs(release_repo):
    assert tag_name(release_repo, "HEAD") is None
    assert tag_name(release_repo, "refs/heads/main") is None
    assert tag_name(release_repo, "refs/tags/v1.1.0^{}") is None
    assert tag_name(release_repo, "refs/tags/") is None
    assert tag_name(release_repo, "v9.9.9") is None


def test_ref_label_reads_the_tag_spellings_and_peeled_forms(release_repo):
    commit(release_repo, "feat: annotated")
    run_git(release_repo, "tag", "-a", "v2.0.0", "-m", "release two")
    for ref in (
        "v2.0.0",
        "refs/tags/v2.0.0",
        "tags/v2.0.0",
        "v2.0.0^{}",
        "v2.0.0^{commit}",
        "refs/tags/v2.0.0^{}",
    ):
        assert ref_label(release_repo, ref) == "v2.0.0", ref


def test_ref_label_reads_the_branch_spellings(release_repo):
    for ref in ("main", "refs/heads/main", "heads/main", "main^{}"):
        assert ref_label(release_repo, ref) == "main", ref
    run_git(release_repo, "branch", "release/1.2.0")
    assert ref_label(release_repo, "refs/heads/release/1.2.0") == "release/1.2.0"


def test_ref_label_is_none_for_other_refs_and_missing_names(release_repo):
    assert ref_label(release_repo, "HEAD") is None
    assert ref_label(release_repo, "refs/heads/nope") is None
    assert ref_label(release_repo, "heads/nope") is None
    assert ref_label(release_repo, "refs/tags/v9.9.9") is None
    assert ref_label(release_repo, "tags/v9.9.9") is None
    assert ref_label(release_repo, "refs/tags/") is None
    assert ref_label(release_repo, "") is None


def test_ref_label_reads_remote_tracking_spellings(release_repo):
    tip = rev_parse(release_repo, "HEAD")
    run_git(release_repo, "update-ref", "refs/remotes/origin/main", tip)
    run_git(
        release_repo, "update-ref", "refs/remotes/upstream/release/2.0", tip
    )
    for ref in (
        "origin/main",
        "refs/remotes/origin/main",
        "remotes/origin/main",
        "origin/main^{}",
        "refs/remotes/origin/main^{commit}",
    ):
        assert ref_label(release_repo, ref) == "main", ref
    assert ref_label(release_repo, "upstream/release/2.0") == "release/2.0"
    assert ref_label(release_repo, "refs/remotes/upstream/release/2.0") == "release/2.0"


def test_ref_label_is_none_for_missing_and_non_commit_remote_refs(release_repo):
    tip = rev_parse(release_repo, "HEAD")
    run_git(release_repo, "update-ref", "refs/remotes/origin/main", tip)
    run_git(
        release_repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main"
    )
    assert ref_label(release_repo, "origin/nope") is None
    assert ref_label(release_repo, "refs/remotes/origin/nope") is None
    assert ref_label(release_repo, "remotes/origin/nope") is None
    assert ref_label(release_repo, "refs/remotes/origin/HEAD") is None
    assert ref_label(release_repo, "origin/HEAD") is None
    assert ref_label(release_repo, "refs/remotes/") is None


def test_two_tags_on_the_to_ref_are_ambiguous(release_repo):
    run_git(release_repo, "tag", "v1.1", "v1.1.0")
    for ref in ("HEAD", "v1.1.0", "v1.1"):
        with pytest.raises(GitError) as error:
            previous_tag(release_repo, ref)
        message = str(error.value)
        assert "v1.1" in message and "v1.1.0" in message
        assert "--from" in message
