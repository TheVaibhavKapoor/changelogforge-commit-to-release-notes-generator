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
