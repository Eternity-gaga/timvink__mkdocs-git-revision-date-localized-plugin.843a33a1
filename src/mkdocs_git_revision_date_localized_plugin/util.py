"""Utility class for mkdocs plugin."""

import logging
import os
import time

from mkdocs_git_revision_date_localized_plugin.ci import raise_ci_warnings
from mkdocs_git_revision_date_localized_plugin.dates import get_date_formats


from git import (
    Repo,
    Git,
    GitCommandError,
    GitCommandNotFound,
    InvalidGitRepositoryError,
    NoSuchPathError,
)

from typing import Dict, List, Tuple

logger = logging.getLogger("mkdocs.plugins")


class Util:
    """Utility class.

    This helps find git and calculate relevant dates.
    """

    def __init__(self, config: Dict, mkdocs_dir: str):
        """Initialize utility class."""
        self.config = config
        self.mkdocs_dir = mkdocs_dir
        self.repo_cache = {}

    def _get_repo(self, path: str) -> Git:
        """Get Git repository object for given path."""
        try:
            if path not in self.repo_cache:
                self.repo_cache[path] = Repo(path, search_parent_directories=True)
            return self.repo_cache[path]
        except (InvalidGitRepositoryError, NoSuchPathError):
            logger.warning(f"Not a valid git repository: {path}")
            raise

    def get_git_commit_timestamp(self, path: str, is_first_commit: bool=False
        ) -> Tuple[str, int]:
        """
        Get a list of commit dates in unix timestamp, starts with the most recent commit.

        Args:
            is_first_commit (bool): if true, get the timestamp of the first commit,
                                    else, get that of the most recent commit.
            path (str): Location of a markdown file that is part of a Git repository.
            is_first_commit (bool): retrieve commit timestamp when file was created.

        Returns:
            tuple[str, int]: commit hash and commit date in unix timestamp.
        """
        try:
            repo = self._get_repo(os.path.dirname(path))
            commits = list(repo.iter_commits(paths=path))
            
            if not commits:
                return ("", 0)
                
            if is_first_commit:
                commit = commits[-1]
            else:
                commit = commits[0]
                
            return (commit.hexsha, commit.committed_date)
        except Exception as e:
            logger.warning(f"Could not get git commit timestamp for {path}: {str(e)}")
            return ("", 0)

    def get_date_formats_for_timestamp(self, commit_timestamp: int, locale:
        str, add_spans: bool=True) -> Dict[str, str]:
        """
        Determine localized date variants for a given timestamp.

        Args:
            commit_timestamp (int): most recent commit date in unix timestamp.
            locale (str, optional): Locale code of language to use. Defaults to 'en'.
            add_spans: Wraps output in <span> elements with unique classes for easy CSS formatting

        Returns:
            dict: Localized date variants.
        """
        date_formats = get_date_formats(commit_timestamp, locale)
        if add_spans:
            return self.add_spans(date_formats)
        return date_formats

    @staticmethod
    def add_spans(date_formats: Dict[str, str]) -> Dict[str, str]:
        """
        Wraps the date string in <span> elements with CSS identifiers.
        """
        return {
            key: f'<span class="git-revision-date-localized-plugin git-revision-date-localized-plugin-{key}">{value}</span>'
            for key, value in date_formats.items()
        }

    @staticmethod
    def parse_git_ignore_revs(filename: str) -> List[str]:
        """
        Parses a file that is the same format as git's blame.ignoreRevsFile and return the list of commit hashes.

        Whitespace, blanklines and comments starting with # are all ignored.
        """
        if not os.path.exists(filename):
            return []
            
        commit_hashes = []
        with open(filename, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    commit_hashes.append(line)
        return commit_hashes

    def get_tag_name_for_commit(self, commit_hash: str) -> str:
        """
        Get the tag name for a specific commit.

        Args:
            commit_hash (str): The commit hash to find tags for

        Returns:
            str: Tag name if found, otherwise empty string
        """
        try:
            repo = self._get_repo(self.mkdocs_dir)
            for tag in repo.tags:
                if tag.commit.hexsha == commit_hash:
                    return tag.name
            return ""
        except Exception as e:
            logger.warning(f"Could not get tag name for commit {commit_hash}: {str(e)}")
            return ""
