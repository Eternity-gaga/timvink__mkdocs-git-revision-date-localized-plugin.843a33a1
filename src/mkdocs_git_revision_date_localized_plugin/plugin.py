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
    config_scheme = ('fallback_to_build_date', config_options.Type(bool,
        default=False)), ('locale', config_options.Type(str, default=None)), (
        'type', config_options.Type(str, default='date')), ('custom_format',
        config_options.Type(str, default='%d. %B %Y')), ('timezone',
        config_options.Type(str, default='UTC')), ('exclude',
        config_options.Type(list, default=[])), ('enable_creation_date',
        config_options.Type(bool, default=False)), ('enabled',
        config_options.Type(bool, default=True)), ('strict', config_options
        .Type(bool, default=True)), ('enable_git_follow', config_options.
        Type(bool, default=True)), ('ignored_commits_file', config_options.
        Type(str, default=None))

    def on_config(self, config: config_options.Config, **kwargs) ->Dict[str,
        Any]:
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
        if not self.config['enabled']:
            return config
            
        # Set default locale from config if not specified
        if self.config['locale'] is None:
            self.config['locale'] = config.get('locale', 'en')
            
        # Initialize utility class
        self.util = Util(
            locale=self.config['locale'],
            fallback_to_build_date=self.config['fallback_to_build_date'],
            type=self.config['type'],
            custom_format=self.config['custom_format'],
            timezone=self.config['timezone'],
            enable_git_follow=self.config['enable_git_follow'],
            ignored_commits_file=self.config['ignored_commits_file']
        )
        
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
        if not self.config['enabled']:
            return markdown
            
        # Skip if page is in exclude list
        if exclude(page.file.src_path, self.config['exclude']):
            return markdown
            
        # Get git revision date for this page
        try:
            revision_date = self.util.get_git_revision_date(
                path=page.file.abs_src_path,
                is_first_commit=self.config['enable_creation_date']
            )
            
            # Store dates in page meta
            page.meta['git_revision_date'] = revision_date
            
            # Replace placeholders in markdown
            markdown = markdown.replace(
                '{{ git_revision_date }}',
                revision_date
            )
            
        except Exception as e:
            if self.config['strict']:
                raise e
            logging.warning(f"Could not get git revision date for {page.file.src_path}: {str(e)}")
            
        return markdown

    def on_post_build(self, config: Dict[str, Any], **kwargs) ->None:
        """
        Run on post build.

        Adds the timeago assets to the build.
        """
        if not self.config['enabled']:
            return
            
        # Copy timeago assets if needed
        if self.config['type'] == 'timeago':
            assets_dir = os.path.join(HERE, 'assets')
            output_dir = os.path.join(config['site_dir'], 'assets')
            os.makedirs(output_dir, exist_ok=True)
            
            for filename in os.listdir(assets_dir):
                if filename.endswith('.js') or filename.endswith('.css'):
                    src_path = os.path.join(assets_dir, filename)
                    dest_path = os.path.join(output_dir, filename)
                    copy_file(src_path, dest_path)
