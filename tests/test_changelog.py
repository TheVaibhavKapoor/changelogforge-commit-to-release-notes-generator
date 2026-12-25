import pytest

from changelogforge.changelog import ChangelogError, insert_release, set_unreleased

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


def test_set_unreleased_replaces_the_body_of_an_existing_section():
    result = set_unreleased(UNRELEASED, body="### Features\n\n- newer work\n")
    assert "## [Unreleased]" in result
    assert "- newer work" in result
    assert "- work in progress" not in result
    assert result.index("## [Unreleased]") < result.index("## [v1.0.0] - 2026-01-02")
    assert "- first release" in result


def test_set_unreleased_is_idempotent():
    once = set_unreleased(UNRELEASED, body="### Features\n\n- newer work\n")
    twice = set_unreleased(once, body="### Features\n\n- newer work\n")
    assert once == twice


def test_set_unreleased_creates_the_section_above_the_newest_release():
    text = "# Changelog\n\n## [v1.0.0] - 2026-01-02\n\n- first release\n"
    result = set_unreleased(text, body="### Fixes\n\n- a fix\n")
    assert result.startswith("# Changelog\n\n## [Unreleased]")
    assert result.index("## [Unreleased]") < result.index("## [v1.0.0] - 2026-01-02")
    assert "- first release" in result


def test_set_unreleased_replaces_subsections_not_appends_them():
    text = (
        "# Changelog\n\n## [Unreleased]\n\n### Features\n\n- old feature\n\n"
        "### Fixes\n\n- old fix\n\n## [v1.0.0] - 2026-01-02\n\n- first release\n"
    )
    result = set_unreleased(text, body="### Fixes\n\n- new fix\n")
    assert "- old feature" not in result
    assert "- old fix" not in result
    assert result.count("### Fixes") == 1
    assert "- first release" in result


def test_set_unreleased_keeps_crlf_line_endings():
    text = "# Changelog\r\n\r\n## [Unreleased]\r\n\r\n- wip\r\n"
    result = set_unreleased(text, body="### Features\n\n- newer\n")
    assert "\r\n" in result
    assert "\n" not in result.replace("\r\n", "")


def test_set_unreleased_gives_an_empty_file_a_title():
    result = set_unreleased("", body="### Features\n\n- newer\n")
    assert result.startswith("# Changelog\n\n## [Unreleased]")
    assert result.endswith("\n")


def test_release_goes_below_the_title_intro_when_there_are_no_releases():
    text = "# Changelog\n\nAll notable changes are recorded here.\n"
    result = insert_release(text, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.startswith(
        "# Changelog\n\nAll notable changes are recorded here.\n\n## [v1.1.0] - 2026-02-03"
    )


@pytest.mark.parametrize(
    "heading",
    [
        "## [1.0.0](https://github.com/o/r/compare/v0.9.0...v1.0.0) - 2026-01-02",
        "## [1.0.0](https://example.com/cmp) (2026-01-02)",
        "## 1.0.0 (2026-01-02)",
        "## v1.0.0 (2026-01-02)",
    ],
)
def test_duplicate_detection_handles_a_linked_or_dated_heading(heading):
    text = f"# Changelog\n\n{heading}\n\n- old\n"
    with pytest.raises(ChangelogError) as error:
        insert_release(text, version="v1.0.0", date="2026-02-03", body=BODY)
    assert "line 3" in str(error.value)


def test_a_linked_heading_does_not_block_a_different_version():
    text = (
        "# Changelog\n\n"
        "## [1.0.0](https://example.com/cmp) - 2026-01-02\n\n- old\n"
    )
    result = insert_release(text, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.index("## [v1.1.0] - 2026-02-03") < result.index("## [1.0.0]")


# A fenced code block is text, not structure. A changelog that documents the
# format with an example heading must not gain a release inside that example.

FENCED_EXAMPLE = """# Changelog

Entries look like this:

```markdown
## [v0.0.1] - 2020-01-01

### Features

- an example
```
"""


def test_a_fenced_heading_does_not_block_a_matching_version():
    text = FENCED_EXAMPLE + "\n## [v1.0.0] - 2026-01-02\n\n- real release\n"
    result = insert_release(text, version="v0.0.1", date="2026-02-03", body=BODY)
    assert result.startswith(FENCED_EXAMPLE)
    assert result.index("## [v0.0.1] - 2026-02-03") < result.index("## [v1.0.0]")


def test_a_release_is_not_inserted_inside_a_fence():
    text = FENCED_EXAMPLE + "\n## [v1.0.0] - 2026-01-02\n\n- real release\n"
    result = insert_release(text, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.index("## [v1.1.0] - 2026-02-03") < result.index("## [v1.0.0]")
    # Everything between the fences is still one untouched code block.
    opening = result.index("```markdown")
    closing = result.index("```", opening + 3)
    assert result.index("- an example") < closing
    assert "## [v1.1.0] - 2026-02-03" not in result[opening:closing]


def test_a_tilde_fence_is_ignored_too():
    text = (
        "# Changelog\n\n~~~\n## [v0.0.1] - 2020-01-01\n~~~\n\n"
        "## [v1.0.0] - 2026-01-02\n\n- real release\n"
    )
    result = insert_release(text, version="v0.0.1", date="2026-02-03", body=BODY)
    assert "# Changelog\n\n~~~\n## [v0.0.1] - 2020-01-01\n~~~\n" in result
    assert result.index("## [v0.0.1] - 2026-02-03") < result.index("## [v1.0.0]")


def test_a_longer_fence_can_contain_a_shorter_one():
    block = "````markdown\n```\n## [v0.0.1] - 2020-01-01\n```\n````\n"
    text = f"# Changelog\n\n{block}\n## [v1.0.0] - 2026-01-02\n\n- real release\n"
    result = insert_release(text, version="v0.0.1", date="2026-02-03", body=BODY)
    assert block in result
    assert result.index("## [v0.0.1] - 2026-02-03") < result.index("## [v1.0.0]")


def test_headings_after_a_closed_fence_are_still_headings():
    text = FENCED_EXAMPLE + "\n## [v1.0.0] - 2026-01-02\n\n- real release\n"
    with pytest.raises(ChangelogError) as error:
        insert_release(text, version="v1.0.0", date="2026-02-03", body=BODY)
    assert "line 13" in str(error.value)


def test_set_unreleased_does_not_pick_a_fenced_unreleased_heading():
    text = (
        "# Changelog\n\n```markdown\n## [Unreleased]\n\n- an example\n```\n\n"
        "## [v1.0.0] - 2026-01-02\n\n- first release\n"
    )
    result = set_unreleased(text, body="### Features\n\n- newer\n")
    assert result.count("## [Unreleased]") == 2
    assert "```markdown\n## [Unreleased]\n\n- an example\n```" in result
    assert result.index("- newer") < result.index("## [v1.0.0]")
    assert "- first release" in result


def test_a_fenced_heading_inside_unreleased_stays_in_the_section():
    text = (
        "# Changelog\n\n## [Unreleased]\n\nWritten like this:\n\n"
        "```markdown\n## [v9.9.9] - 2099-01-01\n```\n\n"
        "## [v1.0.0] - 2026-01-02\n\n- first release\n"
    )
    result = set_unreleased(text, body="")
    assert "## [v9.9.9] - 2099-01-01" not in result
    assert "```markdown" not in result
    assert "## [Unreleased]" in result
    assert "- first release" in result


# A changelog file may start at its first release with no title. The README
# promises the tool adds `# Changelog` when the title is missing.

NO_TITLE = """## [v1.0.0] - 2026-01-02

### Features

- first release
"""


def test_a_file_without_a_title_gets_one():
    result = insert_release(NO_TITLE, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.startswith("# Changelog\n\n## [v1.1.0] - 2026-02-03")
    assert "## [v1.0.0] - 2026-01-02" in result


def test_a_custom_title_is_kept_and_not_duplicated():
    custom = NO_TITLE.replace("## [v1.0.0]", "# Release history\n\n## [v1.0.0]", 1)
    result = insert_release(custom, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.startswith("# Release history\n")
    assert "# Changelog" not in result
    assert result.count("# Release history") == 1


def test_a_fenced_title_does_not_count_as_the_title():
    fenced = "```\n# Changelog\n```\n\n" + NO_TITLE
    result = insert_release(fenced, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.startswith("# Changelog\n\n```\n# Changelog\n```")
    assert result.count("\n# Changelog\n") == 1


def test_set_unreleased_adds_a_missing_title():
    result = set_unreleased(NO_TITLE, body=BODY)
    assert result.startswith("# Changelog\n\n## [Unreleased]")
    assert "## [v1.0.0] - 2026-01-02" in result

# Markdown lets an ATX heading start with up to three spaces. Readers that only
# look at column 0 miss those headings, so the same release lands twice.
INDENTED_HEADING = """# Changelog

   ## [v1.0.0] - 2026-01-02

### Features

- first release
"""


def test_a_heading_with_leading_spaces_is_the_same_release():
    with pytest.raises(ChangelogError) as error:
        insert_release(INDENTED_HEADING, version="v1.0.0", date="2026-02-03", body=BODY)
    message = str(error.value)
    assert "v1.0.0" in message
    assert "line 3" in message


def test_a_release_goes_above_an_indented_heading_and_keeps_it():
    result = insert_release(INDENTED_HEADING, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.index("## [v1.1.0] - 2026-02-03") < result.index("   ## [v1.0.0] - 2026-01-02")
    assert "   ## [v1.0.0] - 2026-01-02" in result
    assert "- first release" in result


def test_set_unreleased_replaces_the_body_of_an_indented_section():
    text = "# Changelog\n\n  ## [Unreleased]\n\n### Fixed\n\n- old notes\n"
    result = set_unreleased(text, body=BODY)
    assert "- add health endpoint (abc1234)" in result
    assert "- old notes" not in result
    assert result.count("[Unreleased]") == 1


def test_a_four_space_indented_heading_is_code_not_a_release():
    text = "# Changelog\n\nExample:\n\n    ## [v1.0.0] - 2026-01-02\n\n## [v0.9.0] - 2025-12-01\n"
    result = insert_release(text, version="v1.0.0", date="2026-02-03", body=BODY)
    assert "## [v1.0.0] - 2026-02-03" in result
    assert "    ## [v1.0.0] - 2026-01-02" in result


# Markdown also lets a heading underline itself with `===` (h1) or `---` (h2)
# instead of a leading `#`. A release or title written that way is still that
# heading.
SETEXT_RELEASE = """# Changelog

[v1.0.0] - 2026-01-02
--------------------

### Features

- first release
"""


def test_a_setext_heading_is_the_same_release():
    with pytest.raises(ChangelogError) as error:
        insert_release(SETEXT_RELEASE, version="v1.0.0", date="2026-02-03", body=BODY)
    message = str(error.value)
    assert "v1.0.0" in message
    assert "line 3" in message


def test_a_release_goes_above_a_setext_heading_and_keeps_it():
    result = insert_release(SETEXT_RELEASE, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.index("## [v1.1.0] - 2026-02-03") < result.index("[v1.0.0] - 2026-01-02")
    assert "[v1.0.0] - 2026-01-02\n--------------------" in result
    assert "- first release" in result


def test_set_unreleased_replaces_the_body_of_a_setext_section():
    text = "# Changelog\n\nUnreleased\n----------\n\n### Fixed\n\n- old notes\n"
    result = set_unreleased(text, body=BODY)
    assert "Unreleased\n----------" in result
    assert "- add health endpoint (abc1234)" in result
    assert "- old notes" not in result
    assert result.count("Unreleased") == 1


def test_a_setext_title_is_kept_and_not_duplicated():
    text = "Changelog\n=========\n\n## [v1.0.0] - 2026-01-02\n\n- old\n"
    result = insert_release(text, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.startswith("Changelog\n=========\n")
    assert "# Changelog" not in result
    assert result.index("## [v1.1.0]") < result.index("## [v1.0.0]")


def test_a_setext_release_goes_below_a_setext_title():
    text = "Changelog\n=========\n\n[v1.0.0] - 2026-01-02\n--------------------\n"
    result = insert_release(text, version="v1.1.0", date="2026-02-03", body=BODY)
    assert result.index("=========") < result.index("## [v1.1.0]") < result.index("[v1.0.0]")


def test_a_dash_line_after_a_blank_line_is_not_a_setext_heading():
    text = "# Changelog\n\n---\n\n## [v0.9.0] - 2025-12-01\n"
    result = insert_release(text, version="v1.0.0", date="2026-02-03", body=BODY)
    assert result.index("## [v1.0.0] - 2026-02-03") < result.index("## [v0.9.0] - 2025-12-01")
    assert "\n---\n" in result


def test_an_indented_line_above_a_dash_line_is_code_not_a_setext_heading():
    text = (
        "# Changelog\n\nExample:\n\n    [v1.0.0] - 2026-01-02\n---\n\n"
        "## [v0.9.0] - 2025-12-01\n"
    )
    result = insert_release(text, version="v1.0.0", date="2026-02-03", body=BODY)
    assert "## [v1.0.0] - 2026-02-03" in result
    assert "    [v1.0.0] - 2026-01-02" in result


def test_a_setext_heading_inside_a_fence_is_not_a_release():
    text = (
        "# Changelog\n\n```\n[v1.0.0] - 2026-01-02\n---\n```\n\n"
        "## [v0.9.0] - 2025-12-01\n"
    )
    result = insert_release(text, version="v1.0.0", date="2026-02-03", body=BODY)
    assert "## [v1.0.0] - 2026-02-03" in result
    assert "[v1.0.0] - 2026-01-02\n---" in result


def test_a_tab_indented_heading_is_code_not_a_release():
    text = "# Changelog\n\n\t## [v1.0.0] - 2026-01-02\n\n## [v0.9.0] - 2025-12-01\n"
    result = insert_release(text, version="v1.0.0", date="2026-02-03", body=BODY)
    assert "## [v1.0.0] - 2026-02-03" in result
    assert "\t## [v1.0.0] - 2026-01-02" in result
