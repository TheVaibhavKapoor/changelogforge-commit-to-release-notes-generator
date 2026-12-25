import pytest

from changelogforge.commits import parse_commit
from changelogforge.render import render_json, render_markdown, render_release_body


def make(subject, body="", sha="a" * 40, short_sha="aaaaaaa"):
    return parse_commit(
        sha=sha,
        short_sha=short_sha,
        subject=subject,
        body=body,
        author="Test Author",
        date="2026-01-01T00:00:00+00:00",
    )


COMMITS = [
    make("feat(api): add health endpoint", short_sha="b111111"),
    make("fix: stop crash on empty input", short_sha="c222222"),
    make("random housekeeping", short_sha="d333333"),
    make("feat!: drop node 18 support", body="BREAKING CHANGE: node 18 is end of life", short_sha="e444444"),
]


def test_markdown_has_title_and_known_sections_in_order():
    text = render_markdown(COMMITS, from_ref="v1.0.0", to_ref="v1.1.0")
    assert text.startswith("# Release notes: v1.1.0")
    order = [
        text.index("## Breaking Changes"),
        text.index("## Features"),
        text.index("## Bug Fixes"),
        text.index("## Other Changes"),
    ]
    assert order == sorted(order)


def test_markdown_omits_empty_sections():
    text = render_markdown([make("fix: one thing")], from_ref="a", to_ref="b")
    assert "## Bug Fixes" in text
    assert "## Features" not in text
    assert "## Breaking Changes" not in text


def test_breaking_commits_are_not_duplicated_in_type_sections():
    text = render_markdown(COMMITS, from_ref="v1.0.0", to_ref="v1.1.0")
    assert text.count("drop node 18 support") == 1


def test_markdown_includes_scope_sha_and_pr():
    text = render_markdown(
        [make("feat(api): add health endpoint (#12)", short_sha="b111111")],
        from_ref="a",
        to_ref="b",
    )
    assert "- **api**: add health endpoint (#12) (b111111)" in text


def test_markdown_links_commits_when_repo_url_given():
    text = render_markdown(
        [make("fix: stop crash", short_sha="c222222")],
        from_ref="a",
        to_ref="b",
        repo_url="https://github.com/acme/app",
    )
    assert "[c222222](https://github.com/acme/app/commit/" + "a" * 40 + ")" in text


def test_markdown_reports_no_changes():
    text = render_markdown([], from_ref="v1.0.0", to_ref="v1.1.0")
    assert "No changes" in text
    assert "v1.0.0" in text


def test_json_output_shape():
    payload = render_json(COMMITS, from_ref="v1.0.0", to_ref="v1.1.0")
    assert payload["from"] == "v1.0.0"
    assert payload["to"] == "v1.1.0"
    assert payload["commit_count"] == 4
    titles = [section["title"] for section in payload["sections"]]
    assert titles == ["Breaking Changes", "Features", "Bug Fixes", "Other Changes"]
    feature = payload["sections"][1]["entries"][0]
    assert feature == {
        "type": "feat",
        "scope": "api",
        "description": "add health endpoint",
        "breaking": False,
        "sha": "a" * 40,
        "short_sha": "b111111",
        "pr": None,
        "author": "Test Author",
        "breaking_note": None,
    }


def test_json_marks_breaking_entries():
    payload = render_json(COMMITS, from_ref="a", to_ref="b")
    breaking = payload["sections"][0]["entries"][0]
    assert breaking["breaking"] is True
    assert breaking["description"] == "drop node 18 support"


def test_footer_text_becomes_breaking_change_detail():
    payload = render_json(
        [make("feat: new parser", body="BREAKING CHANGE: callers must pass a path")],
        from_ref="a",
        to_ref="b",
    )
    entry = payload["sections"][0]["entries"][0]
    assert entry["breaking_note"] == "callers must pass a path"


def test_release_body_can_nest_its_sections_one_level_deeper():
    body = render_release_body([make("feat: add flag")], heading_level=3)
    assert body.startswith("### Features\n")


# A `)` inside the base URL ends the markdown link destination there: the rest
# of the URL and the closing paren land in the changelog as text, at exit 0. The
# other characters pin the same rule for angle brackets, brackets and backslash,
# which are not legal in a bare destination.
UNSAFE_URL_CHARACTERS = ["(", ")", "[", "]", "<", ">", "\\"]

ENCODED = {
    "(": "%28",
    ")": "%29",
    "[": "%5B",
    "]": "%5D",
    "<": "%3C",
    ">": "%3E",
    "\\": "%5C",
}


@pytest.mark.parametrize("character", UNSAFE_URL_CHARACTERS)
def test_an_unsafe_repo_url_character_is_percent_encoded(character):
    text = render_markdown(
        [make("fix: stop crash", short_sha="c222222")],
        from_ref="a",
        to_ref="b",
        repo_url=f"https://example.com/acme{character}app",
    )
    expected = f"[c222222](https://example.com/acme{ENCODED[character]}app/commit/{'a' * 40})"
    assert expected in text


def test_a_repo_url_with_a_balanced_paren_pair_is_encoded_too():
    text = render_markdown(
        [make("fix: stop crash", short_sha="c222222")],
        from_ref="a",
        to_ref="b",
        repo_url="https://example.com/rg(a)",
    )
    assert f"[c222222](https://example.com/rg%28a%29/commit/{'a' * 40})" in text


def test_a_closing_paren_in_the_repo_url_does_not_cut_the_link_short():
    text = render_markdown(
        [make("fix: stop crash", short_sha="c222222")],
        from_ref="a",
        to_ref="b",
        repo_url="https://example.com/acme)app",
    )
    line = next(one for one in text.splitlines() if "c222222" in one)
    assert line == (
        f"- stop crash ([c222222](https://example.com/acme%29app/commit/{'a' * 40}))"
    )


def test_an_already_encoded_repo_url_is_not_encoded_twice():
    text = render_markdown(
        [make("fix: stop crash", short_sha="c222222")],
        from_ref="a",
        to_ref="b",
        repo_url="https://example.com/acme%28app",
    )
    assert "[c222222](https://example.com/acme%28app/commit/" in text
    assert "%2528" not in text


def test_an_invalid_percent_escape_in_the_repo_url_is_left_alone():
    text = render_markdown(
        [make("fix: stop crash", short_sha="c222222")],
        from_ref="a",
        to_ref="b",
        repo_url="https://example.com/acme%zz",
    )
    assert "[c222222](https://example.com/acme%zz/commit/" in text
    assert "%25zz" not in text
