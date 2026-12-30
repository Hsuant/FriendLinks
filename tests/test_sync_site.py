import tempfile
import unittest
from pathlib import Path

import yaml

from generator.sync_site import sync


class SyncSiteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.readme = self.root / 'README.md'
        self.form = self.root / '.github/ISSUE_TEMPLATE/template_friend.yaml'
        self.form.parent.mkdir(parents=True)
        self.site = {
            'title': 'Alice & Bob', 'descr': '随笔 | 代码',
            'link': 'https://example.org/', 'avatar': 'https://example.org/a.png',
            'links': 'https://example.org/friends', 'rss': 'https://example.org/feed',
        }
        block = '<!-- site:start -->\nold\n<!-- site:end -->'
        self.readme.write_bytes(('before\n' + block + '\nafter\n').replace('\n', '\r\n').encode())
        self.form.write_bytes(('body:\n  - type: markdown\n    attributes:\n      value: |\n        Intro\n        '
                               + block.replace('\n', '\n        ') + '\n  - type: textarea\n').encode())

    def test_both_blocks_match_and_rerun_is_stable(self):
        sync(self.root, self.site)
        readme, form = self.readme.read_bytes(), self.form.read_bytes()
        self.assertTrue(readme.startswith(b'before\r\n<!-- site:start -->\r\n'))
        self.assertTrue(readme.endswith(b'<!-- site:end -->\r\nafter\r\n'))
        fields = yaml.safe_load(form)['body']
        self.assertEqual(fields[1], {'type': 'textarea'})
        block = self.readme.read_text(encoding='utf-8').removeprefix('before\n').removesuffix('after\n')
        self.assertEqual(fields[0]['attributes']['value'], 'Intro\n' + block)
        self.assertIn('Alice &amp; Bob', block)
        self.assertIn(r'随笔 \| 代码', block)
        self.assertIn(self.site['links'].encode(), readme)
        self.assertNotIn('邮箱订阅'.encode(), readme)
        sync(self.root, self.site)
        self.assertEqual((readme, form), (self.readme.read_bytes(), self.form.read_bytes()))
        sync(self.root, dict(self.site, rss='', subscribe_url='https://example.org/subscribe'))
        for path in (self.readme, self.form):
            self.assertIn(b'https://example.org/subscribe', path.read_bytes())
            self.assertNotIn(b'https://example.org/feed', path.read_bytes())

    def test_invalid_site_or_broken_markers_do_not_overwrite_files(self):
        original = self.readme.read_bytes()
        for invalid in ({'title': ''}, {'links': 'not-a-url'}, {'descr': 'first\nsecond'}):
            with self.assertRaises(ValueError):
                sync(self.root, dict(self.site, **invalid))
        for damaged in (b'no markers', self.form.read_bytes() * 2):
            self.form.write_bytes(damaged)
            with self.assertRaises(ValueError):
                sync(self.root, self.site)
            self.assertEqual(self.form.read_bytes(), damaged)
            self.assertEqual(self.readme.read_bytes(), original)
