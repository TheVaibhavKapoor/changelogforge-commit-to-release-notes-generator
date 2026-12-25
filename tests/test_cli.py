import json
import os
import stat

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


def test_generate_with_only_a_start_ref_ends_at_head(release_repo, capsys):
    code = run(["generate", "--repo", str(release_repo), "--from", "v1.0.0"])
    assert code == 0
    assert capsys.readouterr().out.startswith("# Release notes: HEAD")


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


def test_ignored_type_is_matched_in_any_case(release_repo, capsys):
    (release_repo / ".changelogforge.toml").write_text('ignore = ["Chore"]\n', encoding="utf-8")
    code = run(["generate", "--repo", str(release_repo), "--from", "v1.0.0", "--to", "v1.1.0"])
    out = capsys.readouterr().out
    assert code == 0
    assert "## Chores" not in out
    assert "tidy" not in out
    assert "## Features" in out


def test_ignored_type_in_any_case_passes_check(repo, capsys):
    (repo / ".changelogforge.toml").write_text('ignore = ["DOCS"]\n', encoding="utf-8")
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "docs: explain usage")
    code = run(["check", "--repo", str(repo), "--from", "v0.1.0", "--to", "HEAD"])
    assert code == 0
    assert "docs" not in capsys.readouterr().out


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


def changelog_file(tmp_path):
    path = tmp_path / "CHANGELOG.md"
    path.write_text(
        "# Changelog\n\n## [v1.0.0] - 2026-01-02\n\n### Features\n\n- first release\n",
        encoding="utf-8",
    )
    return path


def generate_into_changelog(repo, changelog, *extra):
    return run(
        [
            "generate",
            "--repo",
            str(repo),
            "--from",
            "v1.0.0",
            "--to",
            "v1.1.0",
            "--changelog",
            str(changelog),
            *extra,
        ]
    )


def test_changelog_flag_inserts_the_release_above_older_ones(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    code = generate_into_changelog(release_repo, target, "--date", "2026-02-03")
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "## [v1.1.0] - 2026-02-03" in text
    assert text.index("## [v1.1.0]") < text.index("## [v1.0.0]")
    assert "add health endpoint" in text
    assert "- first release" in text
    assert capsys.readouterr().out == ""


def test_changelog_version_can_be_named_explicitly(release_repo, tmp_path):
    target = changelog_file(tmp_path)
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--release-version", "v1.1.0-rc1"
    )
    assert code == 0
    assert "## [v1.1.0-rc1] - 2026-02-03" in target.read_text(encoding="utf-8")


def test_changelog_refuses_a_version_that_is_already_listed(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--release-version", "v1.0.0"
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "v1.0.0" in captured.err
    assert str(target) in captured.err
    assert target.read_bytes() == before


def test_changelog_dry_run_prints_the_section_and_writes_nothing(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--dry-run"
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "## [v1.1.0] - 2026-02-03" in captured.out
    assert "dry run" in captured.err
    assert target.read_bytes() == before


def test_changelog_and_output_are_mutually_exclusive(release_repo, tmp_path):
    target = changelog_file(tmp_path)
    with pytest.raises(SystemExit) as error:
        generate_into_changelog(release_repo, target, "--output", str(tmp_path / "notes.md"))
    assert error.value.code == 2


def test_changelog_rejects_json_output(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(release_repo, target, "--json")
    assert code == 2
    assert "--json" in capsys.readouterr().err
    assert target.read_bytes() == before


def test_changelog_rejects_an_impossible_date(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    code = generate_into_changelog(release_repo, target, "--date", "2026-13-45")
    assert code == 2
    assert "2026-13-45" in capsys.readouterr().err


def test_release_only_flags_need_changelog(release_repo, capsys):
    code = run(
        ["generate", "--repo", str(release_repo), "--from", "v1.0.0", "--to", "v1.1.0", "--dry-run"]
    )
    assert code == 2
    assert "--changelog" in capsys.readouterr().err


def test_changelog_file_that_does_not_exist_exits_two(release_repo, tmp_path, capsys):
    missing = tmp_path / "CHANGELOG.md"
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "v1.1.0",
            "--changelog",
            str(missing),
        ]
    )
    assert code == 2
    assert str(missing) in capsys.readouterr().err
    assert not missing.exists()


def test_changelog_with_no_user_facing_changes_leaves_the_file_alone(repo, tmp_path, capsys):
    target = tmp_path / "CHANGELOG.md"
    target.write_text("# Changelog\n\n## [v1.0.0] - 2026-01-02\n", encoding="utf-8")
    before = target.read_bytes()
    (repo / ".changelogforge.toml").write_text('ignore = ["chore"]\n', encoding="utf-8")
    commit(repo, "feat: base")
    run_git(repo, "tag", "v1.0.1")
    commit(repo, "chore: tidy")
    code = run(
        [
            "generate",
            "--repo",
            str(repo),
            "--from",
            "v1.0.1",
            "--to",
            "HEAD",
            "--changelog",
            str(target),
            "--date",
            "2026-02-03",
            "--release-version",
            "v1.0.2",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "no user-facing changes" in captured.err
    assert target.read_bytes() == before


def test_from_defaults_to_the_previous_tag(release_repo, capsys):
    code = run(
        ["generate", "--repo", str(release_repo), "--to", "v1.1.0", "--json"]
    )
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["from"] == "v1.0.0"
    assert payload["commit_count"] == 4


def test_missing_from_without_a_previous_tag_exits_two(repo, capsys):
    commit(repo, "feat: only commit")
    code = run(["generate", "--repo", str(repo), "--to", "HEAD"])
    assert code == 2
    assert "--from" in capsys.readouterr().err


def test_ambiguous_previous_tag_exits_two_with_the_candidates(release_repo, capsys):
    run_git(release_repo, "tag", "v1.0", "v1.0.0")
    code = run(["generate", "--repo", str(release_repo), "--to", "HEAD"])
    captured = capsys.readouterr()
    assert code == 2
    assert "v1.0" in captured.err and "--from" in captured.err


def test_changelog_needs_a_version_when_to_is_a_sha(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    sha = run_git(release_repo, "rev-parse", "HEAD").strip()
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            sha,
            "--changelog",
            str(target),
        ]
    )
    assert code == 2
    assert "--release-version" in capsys.readouterr().err


def test_check_also_defaults_the_start_ref_to_the_previous_tag(release_repo):
    code = run(["check", "--repo", str(release_repo), "--to", "v1.1.0"])
    assert code == 1


def test_changelog_sections_are_nested_under_the_release_heading(release_repo, tmp_path):
    target = changelog_file(tmp_path)
    generate_into_changelog(release_repo, target, "--date", "2026-02-03")
    text = target.read_text(encoding="utf-8")
    release = text[text.index("## [v1.1.0]") : text.index("## [v1.0.0]")]
    assert "\n### Features\n" in release
    assert "\n## Features\n" not in release


def test_to_defaults_to_head(release_repo, capsys):
    commit(release_repo, "fix: after the last tag")
    code = run(["generate", "--repo", str(release_repo), "--from", "v1.0.0"])
    out = capsys.readouterr().out
    assert code == 0
    assert out.startswith("# Release notes: HEAD")
    assert "after the last tag" in out


def test_to_defaults_to_head_for_check(repo):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "wip")
    code = run(["check", "--repo", str(repo), "--from", "v0.1.0"])
    assert code == 1


def test_default_to_with_changelog_needs_a_release_version(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_text(encoding="utf-8")
    code = run(
        ["generate", "--repo", str(release_repo), "--from", "v1.0.0", "--changelog", str(target)]
    )
    assert code == 2
    assert "--release-version" in capsys.readouterr().err
    assert target.read_text(encoding="utf-8") == before


def test_help_documents_the_head_default(capsys):
    with pytest.raises(SystemExit) as error:
        run(["generate", "--help"])
    assert error.value.code == 0
    assert "(default: HEAD)" in capsys.readouterr().out


def test_check_json_lists_problems_and_exits_one(repo, capsys):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "wip")
    code = run(["check", "--repo", str(repo), "--from", "v0.1.0", "--to", "HEAD", "--json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert code == 1
    assert payload["from"] == "v0.1.0"
    assert payload["to"] == "HEAD"
    assert payload["commit_count"] == 1
    assert payload["problem_count"] == 1
    problem = payload["problems"][0]
    assert problem["description"] == "wip"
    assert problem["type"] is None
    assert problem["reason"] == "no conventional type"
    assert len(problem["short_sha"]) >= 7
    assert captured.err == ""


def test_check_json_reports_a_clean_range(repo, capsys):
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "fix: something")
    code = run(["check", "--repo", str(repo), "--from", "v0.1.0", "--json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert code == 0
    assert payload["commit_count"] == 1
    assert payload["problem_count"] == 0
    assert payload["problems"] == []
    assert captured.err == ""


def test_check_json_names_a_configured_type_gap(repo, capsys):
    (repo / ".changelogforge.toml").write_text('[sections]\nfeat = "Features"\n', encoding="utf-8")
    commit(repo, "feat: base")
    run_git(repo, "tag", "v0.1.0")
    commit(repo, "docs: explain usage")
    code = run(["check", "--repo", str(repo), "--from", "v0.1.0", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 1
    assert payload["problems"][0]["reason"] == "unknown type 'docs'"


def unreleased_changelog(tmp_path):
    path = tmp_path / "CHANGELOG.md"
    path.write_text(
        "# Changelog\n\n## [Unreleased]\n\n- stale note\n\n"
        "## [v1.0.0] - 2026-01-02\n\n### Features\n\n- first release\n",
        encoding="utf-8",
    )
    return path


def test_unreleased_rewrites_the_section_from_the_newest_tag(release_repo, tmp_path, capsys):
    target = unreleased_changelog(tmp_path)
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--to",
            "HEAD",
            "--changelog",
            str(target),
            "--unreleased",
        ]
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "## [Unreleased]" in text
    assert "add health endpoint" in text
    assert "- stale note" not in text
    assert "- first release" in text
    assert text.index("## [Unreleased]") < text.index("## [v1.0.0] - 2026-01-02")
    assert capsys.readouterr().out == ""


def test_unreleased_run_twice_leaves_the_file_byte_identical(release_repo, tmp_path):
    target = unreleased_changelog(tmp_path)
    argv = [
        "generate",
        "--repo",
        str(release_repo),
        "--to",
        "HEAD",
        "--changelog",
        str(target),
        "--unreleased",
    ]
    assert run(argv) == 0
    once = target.read_bytes()
    assert run(argv) == 0
    assert target.read_bytes() == once


def test_unreleased_dry_run_prints_and_writes_nothing(release_repo, tmp_path, capsys):
    target = unreleased_changelog(tmp_path)
    before = target.read_bytes()
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--changelog",
            str(target),
            "--unreleased",
            "--dry-run",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "## [Unreleased]" in captured.out
    assert "dry run" in captured.err
    assert target.read_bytes() == before


def test_unreleased_needs_a_changelog_file(release_repo, capsys):
    code = run(["generate", "--repo", str(release_repo), "--unreleased"])
    assert code == 2
    assert "--changelog" in capsys.readouterr().err


def test_unreleased_refuses_a_release_version(release_repo, tmp_path, capsys):
    target = unreleased_changelog(tmp_path)
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--changelog",
            str(target),
            "--unreleased",
            "--release-version",
            "v2.0.0",
        ]
    )
    assert code == 2
    assert "--release-version" in capsys.readouterr().err


def test_unreleased_refuses_a_date(release_repo, tmp_path, capsys):
    target = unreleased_changelog(tmp_path)
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--changelog",
            str(target),
            "--unreleased",
            "--date",
            "2026-02-03",
        ]
    )
    assert code == 2
    assert "--date" in capsys.readouterr().err


def test_unreleased_with_nothing_since_the_tag_leaves_the_file_alone(repo, tmp_path, capsys):
    target = unreleased_changelog(tmp_path)
    before = target.read_bytes()
    (repo / ".changelogforge.toml").write_text('ignore = ["chore"]\n', encoding="utf-8")
    commit(repo, "feat: base")
    run_git(repo, "tag", "v1.0.0")
    commit(repo, "chore: tidy")
    code = run(
        ["generate", "--repo", str(repo), "--changelog", str(target), "--unreleased"]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "no user-facing changes" in captured.err
    assert target.read_bytes() == before


def test_changelog_keeps_crlf_line_endings_in_a_real_run(release_repo, tmp_path):
    target = tmp_path / "CHANGELOG.md"
    target.write_bytes(
        b"# Changelog\r\n\r\n## [v1.0.0] - 2026-01-02\r\n\r\n### Features\r\n\r\n- first release\r\n"
    )
    code = generate_into_changelog(release_repo, target, "--date", "2026-02-03")
    data = target.read_bytes()
    assert code == 0
    assert b"## [v1.1.0] - 2026-02-03\r\n" in data
    assert b"\n" not in data.replace(b"\r\n", b"")


def test_changelog_that_is_not_utf8_exits_one_and_is_left_alone(
    release_repo, tmp_path, capsys
):
    target = tmp_path / "CHANGELOG.md"
    before = b"# Changelog\n\n## [v1.0.0] - 2026-01-02\n\n### Features\n\n- caf\xe9 release\n"
    target.write_bytes(before)
    code = generate_into_changelog(release_repo, target, "--date", "2026-02-03")
    err = capsys.readouterr().err
    assert code == 1
    assert "UTF-8" in err
    assert str(target) in err
    assert "Traceback" not in err
    assert target.read_bytes() == before


def test_unreleased_stays_below_a_title_and_its_intro(repo, tmp_path):
    commit(repo, "feat: first")
    run_git(repo, "tag", "v1.0.0")
    commit(repo, "fix: after the tag")
    target = tmp_path / "CHANGELOG.md"
    target.write_bytes(b"# Changelog\n\nAll notable changes here.\n")
    code = run(["generate", "--repo", str(repo), "--changelog", str(target), "--unreleased"])
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert text.startswith("# Changelog\n\nAll notable changes here.\n\n## [Unreleased]\n")
    assert "after the tag" in text


def test_unreleased_keeps_a_leading_bom(repo, tmp_path):
    commit(repo, "feat: first")
    run_git(repo, "tag", "v1.0.0")
    commit(repo, "fix: after the tag")
    target = tmp_path / "CHANGELOG.md"
    target.write_bytes(b"\xef\xbb\xbf# Changelog\r\n\r\nAll notable changes here.\r\n")
    code = run(["generate", "--repo", str(repo), "--changelog", str(target), "--unreleased"])
    data = target.read_bytes()
    assert code == 0
    assert data.startswith(b"\xef\xbb\xbf# Changelog\r\n\r\nAll notable changes here.\r\n")
    assert data.index(b"## [Unreleased]") < data.index(b"after the tag")


ALL_LEFT_ALONE_CHANGELOG = (
    b"# Changelog\n\n## [v1.0.0] - 2026-01-02\n\n### Features\n\n- first release\n"
)


def _refuse(*args, **kwargs):
    raise OSError(28, "No space left on device")


def test_changelog_write_failure_leaves_the_original_bytes(
    release_repo, tmp_path, capsys, monkeypatch
):
    out = tmp_path / "out"
    out.mkdir()
    target = out / "CHANGELOG.md"
    target.write_bytes(ALL_LEFT_ALONE_CHANGELOG)
    monkeypatch.setattr(os, "replace", _refuse)
    code = generate_into_changelog(release_repo, target, "--date", "2026-02-03")
    err = capsys.readouterr().err
    assert code == 1
    assert "cannot write" in err
    assert "Traceback" not in err
    assert target.read_bytes() == ALL_LEFT_ALONE_CHANGELOG
    assert [path.name for path in out.iterdir()] == ["CHANGELOG.md"]


def test_a_failed_flush_leaves_the_changelog_untouched(
    release_repo, tmp_path, capsys, monkeypatch
):
    out = tmp_path / "out"
    out.mkdir()
    target = out / "CHANGELOG.md"
    target.write_bytes(ALL_LEFT_ALONE_CHANGELOG)
    monkeypatch.setattr(os, "fsync", _refuse)
    code = generate_into_changelog(release_repo, target, "--date", "2026-02-03")
    assert code == 1
    assert "cannot write" in capsys.readouterr().err
    assert target.read_bytes() == ALL_LEFT_ALONE_CHANGELOG
    assert [path.name for path in out.iterdir()] == ["CHANGELOG.md"]


def test_changelog_replace_keeps_the_file_permissions(release_repo, tmp_path):
    target = tmp_path / "CHANGELOG.md"
    target.write_bytes(ALL_LEFT_ALONE_CHANGELOG)
    os.chmod(target, 0o640)
    code = generate_into_changelog(release_repo, target, "--date", "2026-02-03")
    assert code == 0
    assert stat.S_IMODE(target.stat().st_mode) == 0o640


def test_changelog_symlink_keeps_pointing_at_the_real_file(repo, tmp_path):
    commit(repo, "feat: first")
    run_git(repo, "tag", "v1.0.0")
    commit(repo, "fix: after the tag")
    real = tmp_path / "real.md"
    real.write_bytes(b"# Changelog\n")
    link = tmp_path / "CHANGELOG.md"
    link.symlink_to(real)
    code = run(["generate", "--repo", str(repo), "--changelog", str(link), "--unreleased"])
    assert code == 0
    assert link.is_symlink()
    assert "after the tag" in real.read_text(encoding="utf-8")


def test_output_file_write_failure_leaves_nothing_behind(
    release_repo, tmp_path, capsys, monkeypatch
):
    out = tmp_path / "out"
    out.mkdir()
    target = out / "notes.md"
    monkeypatch.setattr(os, "replace", _refuse)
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
    assert "cannot write" in capsys.readouterr().err
    assert list(out.iterdir()) == []


def test_output_file_is_left_alone_when_the_replace_fails(
    release_repo, tmp_path, monkeypatch
):
    out = tmp_path / "out"
    out.mkdir()
    target = out / "notes.md"
    target.write_bytes(b"old notes\n")
    monkeypatch.setattr(os, "replace", _refuse)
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
    assert target.read_bytes() == b"old notes\n"
    assert [path.name for path in out.iterdir()] == ["notes.md"]


def test_output_file_gets_normal_permissions(release_repo, tmp_path):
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
    umask = os.umask(0)
    os.umask(umask)
    assert code == 0
    assert stat.S_IMODE(target.stat().st_mode) == 0o666 & ~umask


def test_release_version_in_brackets_is_not_doubled(release_repo, tmp_path):
    target = changelog_file(tmp_path)
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--release-version", "[v1.1.0-rc1]"
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "## [v1.1.0-rc1] - 2026-02-03" in text
    assert "[[" not in text


def test_release_version_with_a_newline_is_refused(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo,
        target,
        "--date",
        "2026-02-03",
        "--release-version",
        "0.2.0]\n\n## [9.9.9",
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--release-version" in captured.err
    assert captured.out == ""
    assert target.read_bytes() == before


def test_release_version_with_a_bracket_inside_is_refused(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--release-version", "1.0]x"
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--release-version" in captured.err
    assert target.read_bytes() == before


def test_blank_release_version_is_refused(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--release-version", "   "
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--release-version" in captured.err
    assert target.read_bytes() == before


def test_breaking_note_continuation_reaches_the_changelog(repo, tmp_path):
    target = changelog_file(tmp_path)
    commit(repo, "feat: base")
    run_git(repo, "tag", "v1.0.0")
    commit(
        repo,
        "feat!: new config format\n\nBREAKING CHANGE: the key moved.\nUpdate your file.",
    )
    code = run(
        [
            "generate",
            "--repo",
            str(repo),
            "--from",
            "v1.0.0",
            "--to",
            "HEAD",
            "--changelog",
            str(target),
            "--date",
            "2026-02-03",
            "--release-version",
            "v2.0.0",
        ]
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "the key moved. Update your file." in text


def test_a_config_title_with_a_line_break_writes_nothing(release_repo, tmp_path, capsys):
    (release_repo / ".changelogforge.toml").write_text(
        '[sections]\nfix = "Fixes\\n## [9.9.9] - 2026-12-31"\n', encoding="utf-8"
    )
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(release_repo, target, "--date", "2026-02-03")
    captured = capsys.readouterr()
    assert code == 2
    assert target.read_bytes() == before
    assert "one line" in captured.err
    assert captured.out == ""


def test_repo_url_with_a_line_break_is_refused(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo,
        target,
        "--date",
        "2026-02-03",
        "--repo-url",
        "https://example.com/acme/app\n## [9.9.9] - 2026-12-31",
    )
    captured = capsys.readouterr()
    assert code == 2
    assert target.read_bytes() == before
    assert "--repo-url" in captured.err
    assert captured.out == ""


def test_repo_url_with_a_space_is_refused(release_repo, capsys):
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
            "https://example.com/acme app",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "space" in captured.err
    assert captured.out == ""


def test_repo_url_with_a_paren_writes_a_link_that_still_parses(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--repo-url", "https://example.com/acme(rg"
    )
    captured = capsys.readouterr()
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "https://example.com/acme%28rg/commit/" in text
    assert "](https://example.com/acme(rg/commit/" not in text
    assert captured.err == ""


def test_repo_url_with_a_bracket_reaches_the_changelog_encoded(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--repo-url", "https://example.com/a[b"
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "https://example.com/a%5Bb/commit/" in text
    assert "https://example.com/a[b/commit/" not in text


def test_a_fenced_example_does_not_block_a_release(release_repo, tmp_path):
    target = tmp_path / "CHANGELOG.md"
    example = "```markdown\n## [v1.1.0] - 2020-01-01\n\n- an example\n```\n"
    target.write_text(
        f"# Changelog\n\nWrite entries like this:\n\n{example}\n"
        "## [v1.0.0] - 2026-01-02\n\n### Features\n\n- first release\n",
        encoding="utf-8",
    )
    code = generate_into_changelog(release_repo, target, "--date", "2026-02-03")
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert f"# Changelog\n\nWrite entries like this:\n\n{example}" in text
    assert text.index("## [v1.1.0] - 2026-02-03") < text.index("## [v1.0.0]")


def _bom_changelog(tmp_path):
    path = tmp_path / "CHANGELOG.md"
    path.write_bytes(
        b"\xef\xbb\xbf# Changelog\r\n\r\n## [v1.0.0] - 2026-01-02\r\n\r\n"
        b"### Features\r\n\r\n- first release\r\n"
    )
    return path


def test_dry_run_keeps_a_leading_bom(release_repo, tmp_path, capsys):
    target = _bom_changelog(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(release_repo, target, "--date", "2026-02-03", "--dry-run")
    printed = capsys.readouterr().out
    assert code == 0
    assert target.read_bytes() == before
    assert printed.startswith("\ufeff# Changelog\r\n")
    assert "## [v1.1.0] - 2026-02-03\r\n" in printed
    assert "\n" not in printed.replace("\r\n", "")


def test_dry_run_output_is_what_the_file_gets(release_repo, tmp_path, capsys):
    dry_dir = tmp_path / "dry"
    written_dir = tmp_path / "written"
    dry_dir.mkdir()
    written_dir.mkdir()
    dry = _bom_changelog(dry_dir)
    written = _bom_changelog(written_dir)
    assert generate_into_changelog(release_repo, dry, "--date", "2026-02-03", "--dry-run") == 0
    printed = capsys.readouterr()
    assert "dry run" in printed.err
    assert generate_into_changelog(release_repo, written, "--date", "2026-02-03") == 0
    assert printed.out.encode("utf-8") == written.read_bytes()


def test_unreleased_dry_run_keeps_a_leading_bom(release_repo, tmp_path, capsys):
    target = tmp_path / "CHANGELOG.md"
    target.write_bytes(
        b"\xef\xbb\xbf# Changelog\r\n\r\n## [Unreleased]\r\n\r\n- stale note\r\n\r\n"
        b"## [v1.0.0] - 2026-01-02\r\n\r\n### Features\r\n\r\n- first release\r\n"
    )
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--changelog",
            str(target),
            "--unreleased",
            "--dry-run",
        ]
    )
    printed = capsys.readouterr().out
    assert code == 0
    assert printed.startswith("\ufeff# Changelog\r\n")
    assert "stale note" not in printed


def test_changelog_pointing_at_a_directory_says_it_is_a_directory(release_repo, tmp_path, capsys):
    folder = tmp_path / "docs"
    folder.mkdir()
    code = generate_into_changelog(release_repo, folder, "--date", "2026-02-03")
    err = capsys.readouterr().err
    assert code == 2
    assert "is a directory" in err
    assert "does not exist" not in err


def test_missing_changelog_still_says_it_does_not_exist(release_repo, tmp_path, capsys):
    code = generate_into_changelog(
        release_repo, tmp_path / "absent.md", "--date", "2026-02-03"
    )
    err = capsys.readouterr().err
    assert code == 2
    assert "does not exist" in err


@pytest.mark.parametrize("version", ["Unreleased", "unreleased", "[UNRELEASED]"])
def test_release_version_unreleased_is_refused(release_repo, tmp_path, version, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--release-version", version
    )
    err = capsys.readouterr().err
    assert code == 2
    assert "--unreleased" in err
    assert target.read_bytes() == before

def test_changelog_refuses_a_version_listed_in_an_indented_heading(release_repo, tmp_path, capsys):
    target = tmp_path / "CHANGELOG.md"
    target.write_text(
        "# Changelog\n\n  ## [v1.0.0] - 2026-01-02\n\n### Features\n\n- first release\n",
        encoding="utf-8",
    )
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--release-version", "v1.0.0"
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "v1.0.0" in captured.err
    assert target.read_bytes() == before


def test_changelog_refuses_a_version_listed_in_a_setext_heading(release_repo, tmp_path, capsys):
    target = tmp_path / "CHANGELOG.md"
    target.write_text(
        "# Changelog\n\n[v1.0.0] - 2026-01-02\n--------------------\n\n- first release\n",
        encoding="utf-8",
    )
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--release-version", "v1.0.0"
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "v1.0.0" in captured.err
    assert target.read_bytes() == before


def test_changelog_inserts_above_a_setext_release_and_keeps_it(release_repo, tmp_path, capsys):
    target = tmp_path / "CHANGELOG.md"
    target.write_text(
        "# Changelog\n\n[v1.0.0] - 2026-01-02\n--------------------\n\n- first release\n",
        encoding="utf-8",
    )
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--release-version", "v1.1.0"
    )
    capsys.readouterr()
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert text.index("## [v1.1.0] - 2026-02-03") < text.index(
        "[v1.0.0] - 2026-01-02\n--------------------"
    )


def test_non_utf8_config_exits_two_naming_the_file(release_repo, capsys):
    (release_repo / ".changelogforge.toml").write_bytes(b'other_title = "caf\xe9"\n')
    code = run(["generate", "--repo", str(release_repo), "--from", "v1.0.0", "--to", "v1.1.0"])
    captured = capsys.readouterr()
    assert code == 2
    assert ".changelogforge.toml" in captured.err
    assert "not valid UTF-8" in captured.err
    assert "save it as UTF-8" in captured.err
    assert captured.out == ""


def test_config_directory_exits_two_saying_so(release_repo, capsys):
    folder = release_repo / "confdir"
    folder.mkdir()
    code = run(
        ["check", "--repo", str(release_repo), "--from", "v1.0.0", "--to", "v1.1.0",
         "--config", str(folder)]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "is a directory" in captured.err
    assert captured.out == ""


def test_changelog_needs_a_version_when_to_is_a_short_sha(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_text(encoding="utf-8")
    sha = run_git(release_repo, "rev-parse", "HEAD").strip()
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            sha[:5],
            "--changelog",
            str(target),
        ]
    )
    assert code == 2
    assert "--release-version" in capsys.readouterr().err
    assert target.read_text(encoding="utf-8") == before


@pytest.mark.parametrize("tag", ["abcd", "abcdef0"])
def test_changelog_accepts_a_hex_tag_as_the_release_version(
    release_repo, tmp_path, capsys, tag
):
    target = changelog_file(tmp_path)
    run_git(release_repo, "tag", tag, "HEAD")
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            tag,
            "--changelog",
            str(target),
            "--date",
            "2026-02-03",
        ]
    )
    assert code == 0
    assert f"## [{tag}] - 2026-02-03" in target.read_text(encoding="utf-8")


def test_empty_release_version_is_refused(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo, target, "--date", "2026-02-03", "--release-version", ""
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--release-version" in captured.err
    assert captured.out == ""
    assert target.read_bytes() == before


def test_empty_date_with_changelog_is_refused(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo, target, "--date", "", "--release-version", "v1.1.0"
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--date" in captured.err
    assert target.read_bytes() == before


def test_empty_date_without_changelog_is_refused(release_repo, capsys):
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "v1.1.0",
            "--date",
            "",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--date" in captured.err
    assert "only applies with --changelog" in captured.err
    assert captured.out == ""


def test_empty_release_version_with_unreleased_is_refused(release_repo, tmp_path, capsys):
    target = changelog_file(tmp_path)
    before = target.read_bytes()
    code = generate_into_changelog(
        release_repo, target, "--unreleased", "--release-version", ""
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--release-version" in captured.err
    assert "cannot be combined with --unreleased" in captured.err
    assert target.read_bytes() == before


def test_empty_repo_url_is_refused(release_repo, capsys):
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
            "",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--repo-url" in captured.err
    assert captured.out == ""


def test_empty_from_ref_is_refused(release_repo, capsys):
    code = run(
        ["generate", "--repo", str(release_repo), "--from", "", "--to", "v1.1.0"]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "changelogforge:" in captured.err


def test_empty_changelog_path_is_refused(release_repo, capsys):
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "v1.1.0",
            "--changelog",
            "",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--changelog" in captured.err
    assert "empty" in captured.err
    assert captured.out == ""


def test_empty_output_path_is_refused(release_repo, capsys):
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
            "",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--output" in captured.err
    assert "empty" in captured.err
    assert captured.out == ""


def test_empty_config_path_is_refused(release_repo, capsys):
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "v1.1.0",
            "--config",
            "",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--config" in captured.err
    assert "empty" in captured.err
    assert captured.out == ""


def test_empty_repo_path_is_refused(release_repo, capsys):
    code = run(["generate", "--repo", "", "--from", "v1.0.0", "--to", "v1.1.0"])
    captured = capsys.readouterr()
    assert code == 2
    assert "--repo" in captured.err
    assert "empty" in captured.err
    assert captured.out == ""


def test_check_refuses_an_empty_config_path(release_repo, capsys):
    code = run(
        [
            "check",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "v1.1.0",
            "--config",
            "",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "--config" in captured.err
    assert captured.out == ""


def test_changelog_with_a_full_refs_tags_to_uses_the_bare_tag_name(
    release_repo, tmp_path, capsys
):
    target = changelog_file(tmp_path)
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "refs/tags/v1.1.0",
            "--changelog",
            str(target),
            "--date",
            "2026-02-03",
        ]
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "## [v1.1.0] - 2026-02-03" in text
    assert "refs/tags/" not in text


def test_changelog_with_a_full_refs_tags_hex_tag_does_not_need_release_version(
    release_repo, tmp_path, capsys
):
    target = changelog_file(tmp_path)
    run_git(release_repo, "tag", "abcdef0", "HEAD")
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "refs/tags/abcdef0",
            "--changelog",
            str(target),
            "--date",
            "2026-02-03",
        ]
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "## [abcdef0] - 2026-02-03" in text


def test_changelog_with_a_missing_full_refs_tags_to_exits_two(
    release_repo, tmp_path, capsys
):
    target = changelog_file(tmp_path)
    before = target.read_text(encoding="utf-8")
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "refs/tags/v9.9.9",
            "--changelog",
            str(target),
        ]
    )
    assert code == 2
    assert capsys.readouterr().err.strip()
    assert target.read_text(encoding="utf-8") == before


def test_changelog_with_a_full_refs_heads_to_uses_the_bare_branch_name(
    release_repo, tmp_path, capsys
):
    target = changelog_file(tmp_path)
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "refs/heads/main",
            "--changelog",
            str(target),
            "--date",
            "2026-02-03",
        ]
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "## [main] - 2026-02-03" in text
    assert "refs/heads/" not in text


def test_changelog_with_a_peeled_tag_to_uses_the_bare_tag_name(
    release_repo, tmp_path, capsys
):
    target = changelog_file(tmp_path)
    commit(release_repo, "feat: annotated")
    run_git(release_repo, "tag", "-a", "v1.2.0", "-m", "release one two")
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.1.0",
            "--to",
            "v1.2.0^{}",
            "--changelog",
            str(target),
            "--date",
            "2026-02-03",
        ]
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "## [v1.2.0] - 2026-02-03" in text
    assert "^{}" not in text


def test_changelog_with_a_full_refs_heads_hex_branch_does_not_need_release_version(
    release_repo, tmp_path, capsys
):
    target = changelog_file(tmp_path)
    run_git(release_repo, "branch", "abcdef0", "HEAD")
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "refs/heads/abcdef0",
            "--changelog",
            str(target),
            "--date",
            "2026-02-03",
        ]
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "## [abcdef0] - 2026-02-03" in text


def test_changelog_with_a_missing_full_refs_heads_to_exits_two(
    release_repo, tmp_path, capsys
):
    target = changelog_file(tmp_path)
    before = target.read_text(encoding="utf-8")
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "refs/heads/nope",
            "--changelog",
            str(target),
        ]
    )
    assert code == 2
    assert capsys.readouterr().err.strip()
    assert target.read_text(encoding="utf-8") == before


def test_changelog_with_a_remote_tracking_to_uses_the_bare_branch_name(
    release_repo, tmp_path, capsys
):
    target = changelog_file(tmp_path)
    tip = run_git(release_repo, "rev-parse", "HEAD").strip()
    run_git(release_repo, "update-ref", "refs/remotes/origin/main", tip)
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "origin/main",
            "--changelog",
            str(target),
            "--date",
            "2026-02-03",
        ]
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "## [main] - 2026-02-03" in text
    assert "origin/" not in text


def test_changelog_with_a_full_refs_remotes_to_uses_the_bare_branch_name(
    release_repo, tmp_path, capsys
):
    target = changelog_file(tmp_path)
    tip = run_git(release_repo, "rev-parse", "HEAD").strip()
    run_git(release_repo, "update-ref", "refs/remotes/origin/release/2.0", tip)
    code = run(
        [
            "generate",
            "--repo",
            str(release_repo),
            "--from",
            "v1.0.0",
            "--to",
            "refs/remotes/origin/release/2.0",
            "--changelog",
            str(target),
            "--date",
            "2026-02-03",
        ]
    )
    text = target.read_text(encoding="utf-8")
    assert code == 0
    assert "## [release/2.0] - 2026-02-03" in text
    assert "refs/remotes/" not in text


def test_ambiguous_tag_on_the_to_ref_exits_two(release_repo, capsys):
    run_git(release_repo, "tag", "v1.1", "v1.1.0")
    code = run(["generate", "--repo", str(release_repo), "--to", "v1.1.0"])
    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "v1.1" in captured.err and "v1.1.0" in captured.err
    assert "--from" in captured.err


def test_check_refuses_an_ambiguous_tag_on_the_to_ref(release_repo, capsys):
    run_git(release_repo, "tag", "v1.1", "v1.1.0")
    code = run(["check", "--repo", str(release_repo), "--to", "HEAD"])
    captured = capsys.readouterr()
    assert code == 2
    assert "v1.1" in captured.err and "--from" in captured.err
