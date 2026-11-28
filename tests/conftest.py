import pytest

from tests.gitutil import commit, run_git


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    path.mkdir()
    run_git(path, "init", "-q", "-b", "main")
    return path


@pytest.fixture
def release_repo(repo):
    """A repository with two tags and a mix of commit styles."""
    commit(repo, "chore: initial scaffold")
    run_git(repo, "tag", "v1.0.0")
    commit(repo, "feat(api): add health endpoint")
    commit(repo, "fix: stop crash on empty input")
    commit(repo, "random housekeeping")
    commit(repo, "feat!: drop node 18 support\n\nBREAKING CHANGE: node 18 is end of life")
    run_git(repo, "tag", "v1.1.0")
    return repo
