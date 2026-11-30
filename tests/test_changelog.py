import pytest

from changelogforge.changelog import ChangelogError, insert_release

EXISTING = """# Changelog

All notable changes are recorded here.

## [v1.0.0] - 2026-01-02

### Features

- first release
"""

BODY = "## Features\n\n- add health endpoint (abc1234)\n"


def test_new_release_goes_above_older_releases():
    result = insert_release(EXISTING, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.index("## [v1.1.0] - 2026-02-03") < result.index("## [v1.0.0] - 2026-01-02")
    assert "- add health endpoint (abc1234)" in result
    assert "- first release" in result
    assert result.startswith("# Changelog\n")
    assert "All notable changes are recorded here." in result


def test_insertion_leaves_no_triple_blank_lines():
    result = insert_release(EXISTING, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.endswith("\n")
    assert not result.endswith("\n\n")
    assert "\n\n\n" not in result


def test_duplicate_version_is_refused_with_the_heading_line():
    with pytest.raises(ChangelogError) as error:
        insert_release(EXISTING, version="v1.0.0", date="2026-02-03", body=BODY)
    message = str(error.value)
    assert "v1.0.0" in message
    assert "line 5" in message


@pytest.mark.parametrize(
    "heading",
    ["## v1.0.0", "## [1.0.0] - 2026-01-02", "## [V1.0.0]", "## [v1.0.0]"],
)
def test_duplicate_detection_ignores_brackets_and_the_v_prefix(heading):
    text = f"# Changelog\n\n{heading}\n\n- old\n"
    with pytest.raises(ChangelogError):
        insert_release(text, version="v1.0.0", date="2026-02-03", body=BODY)


def test_crlf_file_keeps_crlf_line_endings():
    text = "# Changelog\r\n\r\n## [v1.0.0] - 2026-01-02\r\n\r\n- old\r\n"
    result = insert_release(text, version="v1.1.0", date="2026-02-03", body=BODY)
    assert "\r\n" in result
    assert "\n" not in result.replace("\r\n", "")


def test_file_without_releases_gets_the_new_release():
    text = "# Changelog\n\nNothing has been released yet.\n"
    result = insert_release(text, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.startswith("# Changelog\n")
    assert "Nothing has been released yet." in result
    assert "## [v1.1.0] - 2026-02-03" in result


def test_empty_file_is_given_a_title():
    result = insert_release("", version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.startswith("# Changelog\n\n## [v1.1.0] - 2026-02-03")
    assert result.endswith("\n")


def test_release_without_body_still_gets_an_heading():
    result = insert_release(EXISTING, version="v1.1.0", date="2026-02-03", body="")
    assert "## [v1.1.0] - 2026-02-03" in result
    assert result.index("## [v1.1.0]") < result.index("## [v1.0.0]")


UNRELEASED = """# Changelog

## [Unreleased]

- work in progress

## [v1.0.0] - 2026-01-02

- first release
"""


@pytest.mark.parametrize("heading", ["## [Unreleased]", "## Unreleased"])
def test_release_goes_below_an_unreleased_section(heading):
    text = UNRELEASED.replace("## [Unreleased]", heading)
    result = insert_release(text, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.index(heading) < result.index("## [v1.1.0] - 2026-02-03")
    assert result.index("## [v1.1.0] - 2026-02-03") < result.index("## [v1.0.0] - 2026-01-02")
    assert "- work in progress" in result


def test_unreleased_subsections_stay_with_their_section():
    text = (
        "# Changelog\n\n## Unreleased\n\n### Features\n\n- wip\n\n"
        "## 1.0.0 - 2026-01-02\n\n- base\n"
    )
    result = insert_release(text, version="1.1.0", date="2026-02-03", body=BODY)
    assert result.index("- wip") < result.index("## [1.1.0] - 2026-02-03")
    assert result.index("## [1.1.0] - 2026-02-03") < result.index("## 1.0.0 - 2026-01-02")


def test_unreleased_as_the_only_section_gets_the_release_after_it():
    text = "# Changelog\n\n## [Unreleased]\n\n- wip\n"
    result = insert_release(text, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.index("## [Unreleased]") < result.index("## [v1.1.0] - 2026-02-03")
    assert "- wip" in result
    assert result.endswith("\n")
    assert not result.endswith("\n\n")
