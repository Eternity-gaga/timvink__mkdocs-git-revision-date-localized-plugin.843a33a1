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
        self.repo_cache = {}

        ignore_commits_file = self.config.get("ignored_commits_file")
        ignore_commits_filepath = os.path.join(mkdocs_dir, ignore_commits_file) if ignore_commits_file else None
        self.ignored_commits = self.parse_git_ignore_revs(ignore_commits_filepath) if ignore_commits_file else []

    def _get_repo(self, path: str) -> Git:
        if not os.path.isdir(path):
            path = os.path.dirname(path)

        if path not in self.repo_cache:
            self.repo_cache[path] = Repo(path, search_parent_directories=True).git
            # Checks if user is running builds on CI
            # and raise appropriate warnings
            raise_ci_warnings(self.repo_cache[path])

        return self.repo_cache[path]

    def get_git_commit_timestamp(self, path: str, is_first_commit: bool=False
        ) ->Tuple[str, int]:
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
            git = self._get_repo(path)
            relative_path = os.path.relpath(path, git.repo.working_tree_dir)
        
            if is_first_commit:
                # Get first commit for the file
                commit_hash = git.rev_list("--max-parents=0", "HEAD", "--", relative_path).split("\n")[0]
                timestamp = int(git.show("-s", "--format=%at", commit_hash))
            else:
                # Get most recent commit for the file
                log_output = git.log("-1", "--format=%H,%at", "--", relative_path)
                commit_hash, timestamp = log_output.split(",")
                timestamp = int(timestamp)
            
            return (commit_hash, timestamp)
        
        except (GitCommandError, GitCommandNotFound, InvalidGitRepositoryError, NoSuchPathError) as e:
            logger.debug(f"Error getting git commit timestamp for {path}: {str(e)}")
            return ("", 0)
        except Exception as e:
            logger.debug(f"Unexpected error getting git commit timestamp for {path}: {str(e)}")
            return ("", 0)

    def get_date_formats_for_timestamp(
        self,
        commit_timestamp: int,
        locale: str,
        add_spans: bool = True,
    ) -> Dict[str, str]:
        """
        Determine localized date variants for a given timestamp.

        Args:
            commit_timestamp (int): most recent commit date in unix timestamp.
            locale (str, optional): Locale code of language to use. Defaults to 'en'.
            add_spans: Wraps output in <span> elements with unique classes for easy CSS formatting

        Returns:
            dict: Localized date variants.
        """
        date_formats = get_date_formats(
            unix_timestamp=commit_timestamp,
            time_zone=self.config.get("timezone"),
            locale=locale,
            custom_format=self.config.get("custom_format"),
        )
        if add_spans:
            date_formats = self.add_spans(date_formats)

        return date_formats

    @staticmethod
    def add_spans(date_formats: Dict[str, str]) -> Dict[str, str]:
        """
        Wraps the date string in <span> elements with CSS identifiers.
        """
        datetime_string = date_formats["datetime"]
        for date_type, date_string in date_formats.items():
            date_formats[date_type] = (
                '<span class="git-revision-date-localized-plugin git-revision-date-localized-plugin-%s" title="%s">%s</span>'
                % (date_type, datetime_string, date_string)
            )
        return date_formats

    @staticmethod
    def parse_git_ignore_revs(filename: str) -> List[str]:
        """
        Parses a file that is the same format as git's blame.ignoreRevsFile and return the list of commit hashes.

        Whitespace, blanklines and comments starting with # are all ignored.
        """
        result = []

        try:
            with open(filename, "rt", encoding="utf-8") as f:
                for line in f:
                    line = line.split("#", 1)[0].strip()
                    if not line:
                        continue
                    result.append(line)
        except FileNotFoundError:
            logger.error(f"File not found: {filename}")
        except Exception as e:
            logger.error(f"An error occurred while reading the file {filename}: {e}")

        return result

    def get_tag_name_for_commit(self, commit_hash: str) -> str:
        """
        Get the tag name for a specific commit.

        Args:
            commit_hash (str): The commit hash to find tags for

        Returns:
            str: Tag name if found, otherwise empty string
        """
        if not commit_hash:
            return ""

        try:
            for path, git in self.repo_cache.items():
                try:
                    # Check if there's a tag pointing to this commit
                    tags = git.tag("--points-at", commit_hash, format="%(refname:short)")
                    if tags:
                        # Return first tag if multiple tags exist for the commit
                        return tags.split("\n")[0]
                except GitCommandError:
                    # Continue checking other repositories in cache
                    continue

            return ""  # No tag found for this commit
        except Exception as e:
            logger.debug(f"Error getting tag for commit {commit_hash}: {str(e)}")
            return ""
