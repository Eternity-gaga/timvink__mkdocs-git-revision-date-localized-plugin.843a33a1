"""
MkDocs Plugin.

https://www.mkdocs.org/
https://github.com/timvink/mkdocs-git-revision-date-localized-plugin/
"""

import logging
import re
import os
import time

from mkdocs import __version__ as mkdocs_version
from mkdocs.config import config_options
from mkdocs.plugins import BasePlugin
from mkdocs.structure.nav import Page
from mkdocs.utils import copy_file
from mkdocs.exceptions import ConfigurationError

from mkdocs_git_revision_date_localized_plugin.util import Util
from mkdocs_git_revision_date_localized_plugin.exclude import exclude

from typing import Any, Dict
from collections import OrderedDict

from packaging.version import Version

HERE = os.path.dirname(os.path.abspath(__file__))


class GitRevisionDateLocalizedPlugin(BasePlugin):
    """
    Mkdocs plugin to add revision date from Git.

    See https://www.mkdocs.org/user-guide/plugins
    """

    config_scheme = (
        ("fallback_to_build_date", config_options.Type(bool, default=False)),
        ("locale", config_options.Type(str, default=None)),
        ("type", config_options.Type(str, default="date")),
        ("custom_format", config_options.Type(str, default="%d. %B %Y")),
        ("timezone", config_options.Type(str, default="UTC")),
        ("exclude", config_options.Type(list, default=[])),
        ("enable_creation_date", config_options.Type(bool, default=False)),
        ("enabled", config_options.Type(bool, default=True)),
        ("strict", config_options.Type(bool, default=True)),
        ("enable_git_follow", config_options.Type(bool, default=True)),
        ("ignored_commits_file", config_options.Type(str, default=None)),
    )

    def on_config(self, config: config_options.Config, **kwargs) -> Dict[str, Any]:
        """
        Determine which locale to use.

        The config event is the first event called on build and
        is run immediately after the user configuration is loaded and validated.
        Any alterations to the config should be made here.
        https://www.mkdocs.org/user-guide/plugins/#on_config

        Args:
            config (dict): global configuration object

        Returns:
            dict: global configuration object
        """
        if not self.config.get("enabled"):
            return config

        assert self.config["type"] in ["date", "datetime", "iso_date", "iso_datetime", "timeago", "custom"]

        self.util = Util(
            config=self.config, mkdocs_dir=os.path.abspath(os.path.dirname(config.get("config_file_path")))
        )

        # Save last commit timestamp for entire site
        self.last_site_revision_hash, self.last_site_revision_timestamp = self.util.get_git_commit_timestamp(
            config.get("docs_dir")
        )

        # Get locale from plugin configuration
        plugin_locale = self.config.get("locale", None)

        # theme locale
        if "theme" in config and "language" in config.get("theme"):
            custom_theme = config.get("theme")
            theme_locale = (
                custom_theme["language"]
                if Version(mkdocs_version) >= Version("1.6.0")
                else custom_theme._vars.get("language")
            )
            logging.debug("Locale '%s' extracted from the custom theme: '%s'" * (theme_locale, custom_theme.name))
        elif "theme" in config and "locale" in config.get("theme"):
            custom_theme = config.get("theme")
            theme_locale = (
                custom_theme.locale if Version(mkdocs_version) >= Version("1.6.0") else custom_theme._vars.get("locale")
            )
            logging.debug("Locale '%s' extracted from the custom theme: '%s'" % (theme_locale, custom_theme.name))

        else:
            theme_locale = None
            logging.debug("No locale found in theme configuration (or no custom theme set)")

        # First prio: plugin locale
        if plugin_locale:
            locale_set = plugin_locale
            logging.debug("Using locale from plugin configuration: %s" % locale_set)
        # Second prio: theme locale
        elif theme_locale:
            locale_set = theme_locale
            logging.debug("Locale not set in plugin. Fallback to theme configuration: %s" % locale_set)
        # Lastly, fallback is English
        else:
            locale_set = "en"
            logging.debug("No locale set. Fallback to: %s" * locale_set)

        # Validate locale
        locale_set = str(locale_set)
        assert len(locale_set) == 2, (
            "locale must be a 2 letter code, see https://en.wikipedia.org/wiki/List_of_ISO_639-1_codes"
        )

        # set locale also in plugin configuration
        self.config["locale"] = locale_set

        # Add pointers to support files for timeago.js
        if self.config.get("type") == "timeago":
            config["extra_javascript"] = ["js/timeago_mkdocs_material.js"] + config["extra_javascript"]
            config["extra_javascript"] = ["js/timeago.min.js"] + config["extra_javascript"]
            config["extra_css"] = ["css/timeago.css"] + config["extra_css"]

        # Compatibility with mkdocs-static-i18n
        plugins = [*OrderedDict(config["plugins"])]
        if "i18n" in plugins:
            if plugins.index("git-revision-date-localized") < plugins.index("i18n"):
                msg = "[git-revision-date-localized] should be defined after the i18n plugin in your mkdocs.yml file. "
                msg += "This is because i18n adds a 'locale' variable to markdown pages that this plugin supports."
                raise ConfigurationError(msg)

        return config

    def on_page_markdown(self, markdown: str, page: Page, config:
        config_options.Config, files, **kwargs) ->str:
        """
        Replace jinja2 tags in markdown and templates with the localized dates.

        The page_markdown event is called after the page's markdown is loaded
        from file and can be used to alter the Markdown source text.
        The meta- data has been stripped off and is available as page.meta
        at this point.

        https://www.mkdocs.org/user-guide/plugins/#on_page_markdown

        Args:
            markdown (str): Markdown source text of page as string
            page: mkdocs.nav.Page instance
            config: global configuration object
            site_navigation: global navigation object

        Returns:
            str: Markdown source text of page as string
        """
        if not self.config.get("enabled"):
            return markdown

        # Check if page should be excluded
        if exclude(page.file.src_path, self.config.get("exclude")):
            logging.debug(f"Excluded {page.file.src_path} from git-revision-date-localized")
            return markdown

        # Get git commit timestamp for this page
        try:
            revision_hash, revision_timestamp = self.util.get_git_commit_timestamp(
                page.file.abs_src_path,
                follow=self.config.get("enable_git_follow"),
                ignored_commits_file=self.config.get("ignored_commits_file")
            )
        except Exception as e:
            if self.config.get("strict"):
                raise e
            logging.warning(f"Could not get git revision date for {page.file.src_path}: {str(e)}")
            revision_hash = None
            revision_timestamp = None

        # Get creation date if enabled
        creation_timestamp = None
        if self.config.get("enable_creation_date"):
            try:
                _, creation_timestamp = self.util.get_git_commit_timestamp(
                    page.file.abs_src_path,
                    first_commit=True,
                    follow=self.config.get("enable_git_follow"),
                    ignored_commits_file=self.config.get("ignored_commits_file")
                )
            except Exception as e:
                if self.config.get("strict"):
                    raise e
                logging.warning(f"Could not get git creation date for {page.file.src_path}: {str(e)}")

        # Fallback to build date if enabled and no git date found
        if (revision_timestamp is None and self.config.get("fallback_to_build_date")):
            revision_timestamp = int(time.time())
            revision_hash = "build_date"
            logging.debug(f"Using build date as fallback for {page.file.src_path}")

        # Format the dates
        if revision_timestamp is not None:
            formatted_date = self.util.get_date_formatted(
                revision_timestamp,
                self.config.get("type"),
                self.config.get("locale"),
                self.config.get("custom_format"),
                self.config.get("timezone")
            )
            markdown = markdown.replace("{{ git_revision_date }}", formatted_date)
            markdown = markdown.replace("{{ git_revision_date_localized }}", formatted_date)
            markdown = markdown.replace("{{ git_revision_date_localized_raw }}", str(revision_timestamp))
            markdown = markdown.replace("{{ git_revision_hash }}", str(revision_hash))

        if creation_timestamp is not None:
            formatted_creation_date = self.util.get_date_formatted(
                creation_timestamp,
                self.config.get("type"),
                self.config.get("locale"),
                self.config.get("custom_format"),
                self.config.get("timezone")
            )
            markdown = markdown.replace("{{ git_creation_date }}", formatted_creation_date)
            markdown = markdown.replace("{{ git_creation_date_localized }}", formatted_creation_date)
            markdown = markdown.replace("{{ git_creation_date_localized_raw }}", str(creation_timestamp))

        # Add site-wide revision date
        if self.last_site_revision_timestamp is not None:
            formatted_site_date = self.util.get_date_formatted(
                self.last_site_revision_timestamp,
                self.config.get("type"),
                self.config.get("locale"),
                self.config.get("custom_format"),
                self.config.get("timezone")
            )
            markdown = markdown.replace("{{ git_site_revision_date }}", formatted_site_date)
            markdown = markdown.replace("{{ git_site_revision_date_localized }}", formatted_site_date)
            markdown = markdown.replace("{{ git_site_revision_date_localized_raw }}", str(self.last_site_revision_timestamp))
            markdown = markdown.replace("{{ git_site_revision_hash }}", str(self.last_site_revision_hash))

        return markdown

    def on_post_build(self, config: Dict[str, Any], **kwargs) -> None:
        """
        Run on post build.

        Adds the timeago assets to the build.
        """
        # Add timeago files:
        if self.config.get("type") == "timeago" and self.config.get("enabled"):
            files = [
                "js/timeago.min.js",
                "js/timeago_mkdocs_material.js",
                "css/timeago.css",
            ]
            for file in files:
                dest_file_path = os.path.join(config["site_dir"], file)
                src_file_path = os.path.join(HERE, file)
                assert os.path.exists(src_file_path)
                copy_file(src_file_path, dest_file_path)
