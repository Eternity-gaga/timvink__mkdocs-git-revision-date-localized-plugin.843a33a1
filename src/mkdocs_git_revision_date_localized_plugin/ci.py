"""
Helper functions related to continuous integration (CI).

This is because often CI runners do not have access to full git history.
"""

import os
import logging


def raise_ci_warnings(repo) ->None:
    """
    Raise warnings when users use plugin on CI build runners.

    Args:
        repo (GitPython.git.repo): The Git repo object.
    """
    if is_shallow_clone(repo):
        logging.warning(
            "This appears to be a shallow clone. On CI systems like GitHub Actions, "
            "this means git history is limited. To get accurate dates, clone the full "
            "repository history by setting 'fetch-depth: 0' in your workflow."
        )
    
    if commit_count(repo) < 50:  # arbitrary threshold for "limited history"
        logging.warning(
            "Limited git history detected (only %d commits). This is common in CI "
            "environments and may affect date accuracy. For full history, ensure your "
            "CI system clones the complete repository.", commit_count(repo)
        )


def commit_count(repo) -> int:
    """
    Determine the number of commits in a repository.

    Args:
        repo (GitPython.Repo.git): Repository.

    Returns:
        count (int): Number of commits.
    """
    return int(repo.rev_list("--count", "HEAD"))


def is_shallow_clone(repo) ->bool:
    """
    Determine if repository is a shallow clone.

    References & Context:
    https://github.com/timvink/mkdocs-git-revision-date-localized-plugin/issues/10
    https://stackoverflow.com/a/37203240/5525118

    Args:
        repo (GitPython.Repo.git): Repository

    Returns:
        bool: If a repo is shallow clone
    """
    return os.path.exists(os.path.join(repo.git_dir, "shallow"))
