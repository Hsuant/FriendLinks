import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from generator.refresh import main, refresh_targets


STATUS = {'repo': 'alice/FriendLinkStatus', 'workflow': 'check_friend_links.yml'}
CIRCLE = {'repo': 'alice/FeedGlide', 'workflow': 'friend_circle_lite.yml'}


@patch.dict(os.environ, GITHUB_REPOSITORY_OWNER='alice', clear=True)
class RefreshTests(unittest.TestCase):
    def test_cdn_output_without_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'outputs'
            os.environ['GITHUB_OUTPUT'] = str(output)
            for config, override, expected in (
                ({}, '', 'alice/CDN'),
                ({'cdn': {'repo': ''}}, '', 'alice/CDN'),
                ({'cdn': {'repo': 'org/assets'}}, ' ', 'org/assets'),
                ({'cdn': {'repo': 'org/assets'}}, 'team/custom', 'team/custom'),
            ):
                with self.subTest(config=config, override=override), patch('generator.refresh.load', return_value=config):
                    os.environ['CDN_REPO'] = override
                    output.write_text('')
                    main()
                    self.assertEqual(output.read_text(), f'cdn_repo={expected}\n')

    def test_invalid_cdn_repository_fails_before_checkout(self):
        with patch('generator.refresh.load', return_value={'cdn': {'repo': 'org/assets'}}):
            for repo in ('assets', 'https://github.com/org/assets', 'org/..', 'org/assets\nother=value'):
                os.environ['CDN_REPO'] = repo
                with self.subTest(repo=repo), self.assertRaisesRegex(ValueError, 'CDN_REPO'):
                    main()

    def test_old_config_and_existing_variables(self):
        self.assertEqual(refresh_targets({}), [])
        os.environ['ENABLE_REFRESH'] = 'true'
        self.assertEqual(refresh_targets({}), [STATUS, CIRCLE])
        os.environ.update(REFRESH_FRIEND_LINK_STATUS='false', FEEDGLIDE_REPO='org/circle')
        self.assertEqual(refresh_targets({}), [dict(CIRCLE, repo='org/circle')])

    def test_config_only_and_empty_variables(self):
        os.environ.update(ENABLE_REFRESH='', REFRESH_FEEDGLIDE='', FRIEND_LINK_STATUS_REPO='')
        refresh = {'enabled': True, 'friend_link_status': {'repo': 'org/status'},
                   'feedglide': {'enabled': False}}
        self.assertEqual(refresh_targets({'refresh': refresh}), [dict(STATUS, repo='org/status')])
        refresh['friend_link_status']['enabled'] = False
        self.assertEqual(refresh_targets({'refresh': refresh}), [])

    def test_variables_override_individual_fields_and_master_switch(self):
        config = {'refresh': {'enabled': False, 'friend_link_status': {'enabled': False},
                              'feedglide': {'enabled': True, 'repo': 'org/blog'}}}
        os.environ.update(REFRESH_FRIEND_LINK_STATUS='true', FRIEND_LINK_STATUS_REPO='org/status')
        self.assertEqual(refresh_targets(config), [])
        os.environ['ENABLE_REFRESH'] = 'true'
        self.assertEqual(refresh_targets(config), [dict(STATUS, repo='org/status'), dict(CIRCLE, repo='org/blog')])
        os.environ['REFRESH_FEEDGLIDE'] = 'false'
        self.assertEqual(refresh_targets(config), [dict(STATUS, repo='org/status')])
        config['refresh']['enabled'] = True
        os.environ['ENABLE_REFRESH'] = 'false'
        self.assertEqual(refresh_targets(config), [])

    def test_only_enabled_targets_require_valid_repository_names(self):
        config = {'refresh': {'enabled': True, 'feedglide': {'enabled': False, 'repo': 'bad'}}}
        self.assertEqual(refresh_targets(config), [STATUS])
        os.environ['REFRESH_FEEDGLIDE'] = 'true'
        with self.assertRaisesRegex(ValueError, 'FEEDGLIDE_REPO'):
            refresh_targets(config)
        os.environ['REFRESH_FEEDGLIDE'] = 'invalid'
        with self.assertRaisesRegex(ValueError, 'REFRESH_FEEDGLIDE'):
            refresh_targets(config)
