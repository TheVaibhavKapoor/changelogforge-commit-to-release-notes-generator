import pytest

from changelogforge.config import ConfigError, load_config
from changelogforge.render import OTHER_TITLE, TYPE_SECTIONS

CONFIG_NAME = ".changelogforge.toml"


def write(repo, text, name=CONFIG_NAME):
    path = repo / name
    path.write_text(text, encoding="utf-8")
    return path


def test_missing_config_file_falls_back_to_defaults(repo):
    config = load_config(repo)
    assert config.sections == TYPE_SECTIONS
    assert config.ignore == frozenset()
    assert config.other_title == OTHER_TITLE
    assert config.repo_url is None
    assert config.source is None


def test_sections_keep_the_declared_order_and_titles(repo):
    write(
        repo,
        """
[sections]
fix = "Fixes"
feat = "New Features"
""",
    )
    config = load_config(repo)
    assert config.sections == (("fix", "Fixes"), ("feat", "New Features"))
    assert config.source is not None


def test_ignore_and_repo_url_are_read(repo):
    write(
        repo,
        """
repo_url = "https://github.com/acme/app"
ignore = ["chore", "ci"]
""",
    )
    config = load_config(repo)
    assert config.ignore == frozenset({"chore", "ci"})
    assert config.repo_url == "https://github.com/acme/app"
    assert config.sections == TYPE_SECTIONS


def test_explicit_path_beats_the_repository_file(repo, tmp_path):
    write(repo, 'repo_url = "https://github.com/repo/one"\n')
    explicit = tmp_path / "custom.toml"
    explicit.write_text('repo_url = "https://github.com/explicit/two"\n', encoding="utf-8")
    assert load_config(repo, explicit).repo_url == "https://github.com/explicit/two"


def test_missing_explicit_path_is_an_error(repo, tmp_path):
    with pytest.raises(ConfigError) as error:
        load_config(repo, tmp_path / "nope.toml")
    assert "nope.toml" in str(error.value)


def test_unknown_top_level_key_is_rejected(repo):
    write(repo, 'sectons = { feat = "Features" }\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert "sectons" in str(error.value)


def test_unknown_section_title_type_is_rejected(repo):
    write(repo, "[sections]\nfeat = 3\n")
    with pytest.raises(ConfigError):
        load_config(repo)


def test_ignore_must_be_a_list_of_strings(repo):
    write(repo, 'ignore = "chore"\n')
    with pytest.raises(ConfigError):
        load_config(repo)


def test_invalid_toml_reports_the_file(repo):
    write(repo, "[sections\nfeat = 'x'\n")
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert CONFIG_NAME in str(error.value)


def test_blank_section_title_is_rejected(repo):
    write(repo, '[sections]\nfeat = "  "\n')
    with pytest.raises(ConfigError):
        load_config(repo)


def test_two_types_with_one_title_are_rejected(repo):
    write(repo, '[sections]\nfeat = "Changes"\nfix = "Changes"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    message = str(error.value)
    assert "feat" in message and "fix" in message
    assert "Changes" in message


def test_a_section_cannot_take_the_breaking_changes_title(repo):
    write(repo, '[sections]\nfeat = "Breaking Changes"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert "Breaking Changes" in str(error.value)


def test_a_section_cannot_take_the_other_changes_title(repo):
    write(repo, '[sections]\nfeat = "Other Changes"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert "Other Changes" in str(error.value)


def test_other_title_cannot_collide_with_a_section(repo):
    write(repo, '[sections]\nfeat = "Features"\nother_title = "Features"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert "Features" in str(error.value)


def test_other_title_cannot_be_breaking_changes(repo):
    write(repo, 'other_title = "Breaking Changes"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert "Breaking Changes" in str(error.value)


def test_blank_section_type_is_rejected(repo):
    write(repo, '[sections]\n"  " = "Features"\n')
    with pytest.raises(ConfigError):
        load_config(repo)


def test_section_types_are_read_case_insensitively(repo):
    write(repo, '[sections]\nFeat = "Features"\nFIX = "Fixes"\n')
    config = load_config(repo)
    assert config.sections == (("feat", "Features"), ("fix", "Fixes"))


def test_two_types_differing_only_in_case_are_rejected(repo):
    write(repo, '[sections]\nfeat = "Features"\nFeat = "New"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert "feat" in str(error.value)


def test_ignore_types_are_read_case_insensitively(repo):
    write(repo, 'ignore = ["Chore", " CI ", "Docs"]\n')
    config = load_config(repo)
    assert config.ignore == frozenset({"chore", "ci", "docs"})


def test_ignore_entries_share_the_case_of_their_section(repo):
    write(repo, 'ignore = ["Docs"]\n\n[sections]\nDOCS = "Documentation"\n')
    config = load_config(repo)
    assert config.known_types == {"docs"}


def test_blank_ignore_entry_is_rejected(repo):
    write(repo, 'ignore = ["chore", "  "]\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    message = str(error.value)
    assert "ignore" in message
    assert "blank" in message


def test_a_section_title_with_a_line_break_is_rejected(repo):
    write(repo, '[sections]\nfix = "Fixes\\n## [9.9.9] - 2026-12-31"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    message = str(error.value)
    assert "fix" in message
    assert "one line" in message


def test_a_section_title_with_a_carriage_return_is_rejected(repo):
    write(repo, '[sections]\nfix = "Fixes\\r\\n## [9.9.9] - 2026-12-31"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert "one line" in str(error.value)


def test_a_section_title_with_a_tab_is_rejected(repo):
    write(repo, '[sections]\nfix = "Fixes\\tand more"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert "control character" in str(error.value)


def test_other_title_with_a_line_break_is_rejected(repo):
    write(repo, 'other_title = "Else\\n## [7.7.7] - 2026-12-31"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    message = str(error.value)
    assert "other_title" in message
    assert "one line" in message


def test_repo_url_with_a_line_break_is_rejected(repo):
    write(repo, 'repo_url = "https://example.com/acme/app\\n## [8.8.8] - 2026-12-31"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    message = str(error.value)
    assert "repo_url" in message
    assert "one URL" in message


def test_repo_url_with_a_space_is_rejected(repo):
    write(repo, 'repo_url = "https://example.com/acme app"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert "space" in str(error.value)


def test_ordinary_titles_and_urls_are_still_accepted(repo):
    write(
        repo,
        'repo_url = "https://example.com/acme/app.git"\n'
        'other_title = "Everything Else"\n\n'
        '[sections]\nfix = "Bug Fixes (core) & API: 2nd pass"\n',
    )
    config = load_config(repo)
    assert config.sections == (("fix", "Bug Fixes (core) & API: 2nd pass"),)
    assert config.other_title == "Everything Else"
    assert config.repo_url == "https://example.com/acme/app.git"


def test_non_utf8_config_reports_the_file_and_how_to_fix_it(repo):
    (repo / CONFIG_NAME).write_bytes(b'other_title = "caf\xe9"\n')
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    message = str(error.value)
    assert CONFIG_NAME in message
    assert "UTF-8" in message
    assert "byte 18" in message


def test_directory_as_explicit_config_is_an_error(repo):
    folder = repo / "confdir"
    folder.mkdir()
    with pytest.raises(ConfigError) as error:
        load_config(repo, folder)
    message = str(error.value)
    assert "confdir" in message
    assert "is a directory" in message


def test_directory_at_the_default_config_path_is_an_error(repo):
    (repo / CONFIG_NAME).mkdir()
    with pytest.raises(ConfigError) as error:
        load_config(repo)
    assert "is a directory" in str(error.value)
