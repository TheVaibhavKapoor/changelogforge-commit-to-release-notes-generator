import os
import subprocess

GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "Test Author",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test Author",
    "GIT_COMMITTER_EMAIL": "test@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
}


def run_git(repo, *args):
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        env=GIT_ENV,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def commit(repo, message, filename=None, content=None):
    name = filename or "file.txt"
    with open(os.path.join(repo, name), "a", encoding="utf-8") as handle:
        handle.write((content or message) + "\n")
    run_git(repo, "add", name)
    run_git(repo, "commit", "-m", message)
