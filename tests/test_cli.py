import json
import os

import pytest

from changelogforge.cli import main
from tests.gitutil import commit, run_git


def run(argv):
    return main(argv)


def test_version_flag_exits_zero(capsys):
    with pytest.raises(SystemExit) as error:
        run(["--version"])
    assert error.value.code == 0
    assert "changelogforge" in capsys.readouterr().out


def test_generate_writes_markdown_to_stdout(release_repo, capsys):
    code = run(["generate", "--repo", str(release_repo), "--from", "v1.0.0", "--to", "v1.1.0"])
    out = capsys.readouterr().out
    assert code == 0
    assert "# Release notes: v1.1.0" in out
    assert "## Features" in out


def test_generate_json_flag_emits_parseable_json(release_repo, capsys):
    code = run(
        ["generate", "--repo", str(release_repo), "--from", "v1.0.0", "--to", "v1.1.0", "--json"]
    )
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["commit_count"] == 4


def test_generate_writes_output_file(release_repo, tmp_path, capsys):
    target = tmp_path / "notes.md"
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "v1.1.0",
            "--output",
            str(target),
        ]
    )
    assert code == 0
    assert target.read_text(encoding="utf-8").startswith("# Release notes: v1.1.0")
    assert capsys.readouterr().out == ""


def test_unknown_tag_exits_two_with_message(release_repo, capsys):
    code = run(["generate", "--repo", str(release_repo), "--from", "v9.9.9", "--to", "v1.1.0"])
    captured = capsys.readouterr()
    assert code == 2
    assert "v9.9.9" in captured.err
    assert captured.out == ""


def test_missing_required_flag_exits_two(release_repo):
    with pytest.raises(SystemExit) as error:
        run(["generate", "--repo", str(release_repo), "--from", "v1.0.0"])
    assert error.value.code == 2


def test_not_a_git_repository_exits_two(tmp_path, capsys):
    code = run(["generate", "--repo", str(tmp_path), "--from", "v1.0.0", "--to", "v1.1.0"])
    assert code == 2
    assert "git" in capsys.readouterr().err.lower()


def test_empty_range_reports_no_changes(release_repo, capsys):
    code = run(["generate", "--repo", str(release_repo), "--from", "v1.1.0", "--to", "v1.1.0"])
    assert code == 0
    assert "No changes" in capsys.readouterr().out


def test_repo_url_flag_adds_commit_links(release_repo, capsys):
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "v1.1.0",
            "--repo-url",
            "https://github.com/acme/app",
        ]
    )
    assert code == 0
    assert "https://github.com/acme/app/commit/" in capsys.readouterr().out


def test_output_directory_that_does_not_exist_exits_one(release_repo, tmp_path, capsys):
    target = tmp_path / "missing" / "notes.md"
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "v1.1.0",
            "--output",
            str(target),
        ]
    )
    assert code == 1
    assert "missing" in capsys.readouterr().err


def test_merge_commits_can_be_included_explicitly(repo, capsys):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    run_git(repo, "checkout", "-q", "-b", "topic")
    commit(repo, "feat: topic work", "topic.txt")
    run_git(repo, "checkout", "-q", "main")
    commit(repo, "fix: main work", "main.txt")
    run_git(repo, "merge", "--no-ff", "-m", "Merge pull request #5 from topic", "topic")
    code = run(
        ["generate", "--repo", str(repo), "--from", "v0.1.0", "--to", "HEAD", "--include-merges"]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "#5" in out


def test_repository_config_controls_titles_and_ignored_types(release_repo, capsys):
    (release_repo / ".changelogforge.toml").write_text(
        '[sections]\nfeat = "New Features"\nfix = "Fixes"\n', encoding="utf-8"
    )
    code = run(["generate", "--repo", str(release_repo), "--from", "v1.0.0", "--to", "v1.1.0"])
    out = capsys.readouterr().out
    assert code == 0
    assert "## New Features" in out
    assert "## Features" not in out


def test_ignored_type_is_dropped(release_repo, capsys):
    (release_repo / ".changelogforge.toml").write_text('ignore = ["chore"]\n', encoding="utf-8")
    code = run(["generate", "--repo", str(release_repo), "--from", "v1.0.0", "--to", "v1.1.0"])
    out = capsys.readouterr().out
    assert code == 0
    assert "## Chores" not in out
    assert "## Features" in out


def test_breaking_change_of_an_ignored_type_still_surfaces(repo, capsys):
    (repo / ".changelogforge.toml").write_text('ignore = ["chore"]\n', encoding="utf-8")
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "chore!: drop python 3.9\n\nBREAKING CHANGE: python 3.9 is end of life")
    code = run(["generate", "--repo", str(repo), "--from", "v0.1.0", "--to", "HEAD"])
    out = capsys.readouterr().out
    assert code == 0
    assert "## Breaking Changes" in out
    assert "drop python 3.9" in out


def test_config_repo_url_is_used_and_flag_overrides_it(release_repo, capsys):
    (release_repo / ".changelogforge.toml").write_text(
        'repo_url = "https://github.com/acme/app"\n', encoding="utf-8"
    )
    run(["generate", "--repo", str(release_repo), "--from", "v1.0.0", "--to", "v1.1.0"])
    assert "https://github.com/acme/app/commit/" in capsys.readouterr().out
    run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "v1.1.0",
            "--repo-url",
            "https://github.com/acme/other",
        ]
    )
    out = capsys.readouterr().out
    assert "https://github.com/acme/other/commit/" in out
    assert "acme/app/commit/" not in out


def test_invalid_config_exits_two_with_the_problem(release_repo, capsys):
    (release_repo / ".changelogforge.toml").write_text("sectons = {}\n", encoding="utf-8")
    code = run(["generate", "--repo", str(release_repo), "--from", "v1.0.0", "--to", "v1.1.0"])
    captured = capsys.readouterr()
    assert code == 2
    assert "sectons" in captured.err
    assert captured.out == ""


def test_check_passes_on_conventional_history(repo, capsys):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "fix: something")
    code = run(["check", "--repo", str(repo), "--from", "v0.1.0", "--to", "HEAD"])
    assert code == 0


def test_check_lists_unconventional_subjects_and_exits_one(repo, capsys):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "wip")
    code = run(["check", "--repo", str(repo), "--from", "v0.1.0", "--to", "HEAD"])
    captured = capsys.readouterr()
    assert code == 1
    assert "wip" in captured.out


def test_check_flags_types_missing_from_the_configured_sections(repo, capsys):
    (repo / ".changelogforge.toml").write_text('[sections]\nfeat = "Features"\n', encoding="utf-8")
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "docs: explain usage")
    code = run(["check", "--repo", str(repo), "--from", "v0.1.0", "--to", "HEAD"])
    captured = capsys.readouterr()
    assert code == 1
    assert "docs" in captured.out


def test_check_accepts_ignored_types(repo, capsys):
    (repo / ".changelogforge.toml").write_text('ignore = ["docs"]\n', encoding="utf-8")
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "docs: explain usage")
    code = run(["check", "--repo", str(repo), "--from", "v0.1.0", "--to", "HEAD"])
    assert code == 0


def test_check_with_a_bad_ref_exits_two(repo, capsys):
    commit(repo, "feat: base")
    code = run(["check", "--repo", str(repo), "--from", "v9.9.9", "--to", "HEAD"])
    assert code == 2
    assert "v9.9.9" in capsys.readouterr().err
