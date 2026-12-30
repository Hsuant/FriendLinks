import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from config.friend_schema import normalize_entry, parse_issue_body
from generator.main import build_link_data, fetch_open_issues, main, write_outputs


SITE = {'title': 'Alice', 'descr': 'Blog', 'link': 'https://example.org/',
        'avatar': 'https://example.org/icon.png', 'links': 'https://example.org/friends'}

CFG = {
    'issues': {
        'active_label': 'active',
        'blocking_labels': ['activate', 'checklist', 'suspend', 'needs-fix'],
        'groups': ['玄阁', '玄主'],
    }
}


def make_issue(number, labels, link='https://friend.example/', pull_request=False):
    body = '```json\n' + json.dumps(
        {
            'title': f'Friend {number}',
            'link': link,
            'avatar': 'https://friend.example/avatar.png',
            'descr': 'A friend blog',
        }
    ) + '\n```'
    issue = {
        'number': number,
        'body': body,
        'labels': [{'name': label} for label in labels],
    }
    if pull_request:
        issue['pull_request'] = {'url': 'https://api.github.com/example'}
    return issue


class GeneratorTests(unittest.TestCase):
    @patch.dict('os.environ', GITHUB_TOKEN='test', GITHUB_REPOSITORY='alice/my-links')
    @patch('generator.main.write_outputs')
    @patch('generator.main.fetch_open_issues', return_value=[])
    def test_issue_repo_defaults_to_current_repository(self, fetch, write):
        for repo, expected in [('', 'alice/my-links'), ('org/custom', 'org/custom')]:
            with patch('generator.main.load', return_value={'site': dict(SITE, private='hidden'), 'issues': dict(CFG['issues'], repo=repo)}):
                main()
                self.assertEqual(fetch.call_args.args[0], expected)
                self.assertEqual(write.call_args.args[3], dict(SITE, issues_repo=expected))

    @patch.dict('os.environ', GITHUB_TOKEN='test', GITHUB_REPOSITORY='')
    def test_missing_issue_source_fails_before_request(self):
        with patch('generator.main.load', return_value=CFG), self.assertRaisesRegex(RuntimeError, 'issues.repo'):
            main()

    def test_parse_and_normalize_allowlisted_fields(self):
        raw = {
            'title': ' Friend ',
            'link': 'https://friend.example/',
            'avatar': 'https://friend.example/avatar.png',
            'descr': ' Desc ',
            'private_token': 'must-not-leak',
        }
        entry = normalize_entry(raw)
        self.assertEqual(entry['title'], 'Friend')
        self.assertNotIn('private_token', entry)
        self.assertEqual(entry['topimg'], '')

    def test_normalize_rejects_insecure_or_credential_url(self):
        raw = {
            'title': 'Friend',
            'link': 'http://friend.example/',
            'avatar': 'https://friend.example/avatar.png',
            'descr': 'Desc',
        }
        with self.assertRaises(ValueError):
            normalize_entry(raw)
        raw['link'] = 'https://user:pass@friend.example/'
        with self.assertRaises(ValueError):
            normalize_entry(raw)

    def test_parse_issue_requires_json_block(self):
        with self.assertRaises(ValueError):
            parse_issue_body('no fenced config')

    def test_build_filters_blocks_prs_duplicates_and_status_groups(self):
        issues = [
            make_issue(1, ['active', '玄主']),
            make_issue(2, ['active', 'needs-fix', '玄阁']),
            make_issue(3, ['needs-fix']),
            make_issue(4, ['active'], pull_request=True),
            make_issue(5, ['active', '玄阁'], link='https://friend.example'),
        ]
        active, grouped = build_link_data(issues, CFG)
        self.assertEqual([item['title'] for item in active], ['Friend 1'])
        self.assertEqual(list(grouped), ['玄阁', '玄主'])
        self.assertEqual([item['title'] for item in grouped['玄主']], ['Friend 1'])
        self.assertEqual(grouped['玄阁'], [])

    def test_invalid_active_issue_fails_instead_of_publishing_partial_data(self):
        issue = make_issue(9, ['active'])
        issue['body'] = '```json\n{"title": ""}\n```'
        with self.assertRaises(ValueError):
            build_link_data([issue], CFG)

    def test_write_outputs_creates_site_active_and_display_groups(self):
        entry = normalize_entry({
            'title': 'Friend',
            'link': 'https://friend.example/',
            'avatar': 'https://friend.example/avatar.png',
            'descr': 'Desc',
        })
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir) / 'links'
            write_outputs(output_dir, [entry], {'玄阁': [], '玄主': [entry]}, SITE)
            self.assertEqual(json.loads((output_dir / 'site.json').read_bytes()), SITE)
            names = sorted(path.name for path in output_dir.iterdir())
            self.assertEqual(names, ['active.json', 'site.json', '玄主.json', '玄阁.json'])
            data = json.loads((output_dir / 'active.json').read_text(encoding='utf-8'))
            self.assertEqual(data['version'], 'v1')
            self.assertEqual(data['content'][0]['link'], 'https://friend.example/')
            with self.assertRaises(ValueError):
                write_outputs(output_dir / 'invalid', [], {'site': []}, SITE)

    def test_fetch_issues_follows_pagination_until_short_page(self):
        first_page = [{'number': number} for number in range(100)]
        second_page = [{'number': 100}]
        with patch('generator.main.get_json', side_effect=[first_page, second_page]) as request:
            issues = fetch_open_issues('owner/repo', 'token')
        self.assertEqual(len(issues), 101)
        self.assertEqual(request.call_count, 2)
        self.assertEqual(request.call_args_list[0].kwargs['token'], 'token')
        self.assertEqual(request.call_args_list[1].kwargs['params']['page'], 2)

    def test_fetch_issues_rejects_non_list_payload(self):
        with patch('generator.main.get_json', return_value={'message': 'rate limited'}):
            with self.assertRaises(RuntimeError):
                fetch_open_issues('owner/repo', 'token')


if __name__ == '__main__':
    unittest.main()
