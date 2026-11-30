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
