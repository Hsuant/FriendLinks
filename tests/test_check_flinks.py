import ipaddress
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from check_flinks.main import (
    LinkTester,
    generate_md_report,
    is_reachable,
    main,
    quarantine_issue,
    update_labels,
    validate_issue_config,
    validate_public_url,
)
from config.friend_schema import validate_https_syntax


def resolver_for(mapping):
    def resolver(hostname, port, **kwargs):
        if hostname in mapping:
            address = mapping[hostname]
        else:
            try:
                address = str(ipaddress.ip_address(hostname))
            except ValueError:
                address = '93.184.216.34'
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (address, port))]
    return resolver


class FakeResponse:
    def __init__(self, status_code, headers=None):
        self.status_code = status_code
        self.headers = headers or {}
        self.closed = False

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.responses.pop(0)


class FakeLabel:
    def __init__(self, name):
        self.name = name


class FakeIssue:
    def __init__(self, labels):
        self.labels = [FakeLabel(label) for label in labels]
        self.added = []
        self.removed = []

    def remove_from_labels(self, name):
        self.removed.append(name)
        self.labels = [label for label in self.labels if label.name != name]

    def add_to_labels(self, name):
        self.added.append(name)
        self.labels.append(FakeLabel(name))


class CheckerTests(unittest.TestCase):
    def setUp(self):
        self.cfg = {
            'request': {'ssl': True},
            'check_links': {
                'timeout': 2,
                'attempts': 2,
                'required_successes': 1,
                'interval_seconds': 0,
                'max_redirects': 2,
            },
        }

    def test_url_syntax_requires_https_without_credentials(self):
        self.assertEqual(validate_https_syntax('https://example.com/'), 'https://example.com/')
        for url in (
            'http://example.com/',
            'https://u:p@example.com/',
            'ftp://example.com/',
            'https://example.com:abc/',
            'https://exa mple.com/',
        ):
            with self.assertRaises(ValueError):
                validate_https_syntax(url)

    def test_public_url_rejects_private_or_mixed_dns_results(self):
        with self.assertRaises(ValueError):
            validate_public_url('https://internal.example/', resolver_for({'internal.example': '10.0.0.8'}))
        with self.assertRaises(ValueError):
            validate_public_url('https://mixed.example/', resolver_for({'mixed.example': '127.0.0.1'}))
        self.assertEqual(
            validate_public_url('https://public.example/', resolver_for({'public.example': '93.184.216.34'})),
            'https://public.example/',
        )

    def test_redirect_to_private_address_is_blocked_before_request(self):
        tester = LinkTester(self.cfg, resolver_for({'public.example': '93.184.216.34'}))
        tester.session = FakeSession([
            FakeResponse(302, {'location': 'https://127.0.0.1/admin'}),
        ])
        with self.assertRaises(ValueError):
            tester._request_once('https://public.example/')
        self.assertEqual(len(tester.session.calls), 1)

    def test_successful_request_accepts_2xx_and_closes_response(self):
        tester = LinkTester(self.cfg, resolver_for({'public.example': '93.184.216.34'}))
        response = FakeResponse(200)
        tester.session = FakeSession([response])
        self.assertTrue(tester._request_once('https://public.example/')[0])
        self.assertTrue(response.closed)
        self.assertFalse(tester.session.calls[0][1]['allow_redirects'])

    def test_issue_config_requires_both_urls(self):
        config = validate_issue_config({
            'title': 'Example',
            'link': 'https://example.com/',
            'avatar': 'https://example.com/avatar.png',
            'descr': 'Example blog',
        })
        self.assertIn('avatar', config)
        with self.assertRaises(ValueError):
            validate_issue_config({
                'title': 'Example',
                'link': 'https://example.com/',
                'descr': 'Example blog',
            })

    def test_label_state_never_auto_publishes_and_blocks_failures(self):
        passing_issue = FakeIssue(['active', 'activate', 'needs-fix', '玄主'])
        update_labels(passing_issue, True)
        self.assertEqual({label.name for label in passing_issue.labels}, {'玄主'})

        failing_issue = FakeIssue(['active', 'checklist'])
        update_labels(failing_issue, False)
        self.assertEqual({label.name for label in failing_issue.labels}, {'checklist', 'needs-fix'})

        quarantined = FakeIssue(['active', 'activate', 'suspend'])
        quarantine_issue(quarantined)
        self.assertEqual({label.name for label in quarantined.labels}, {'suspend'})

    @patch('check_flinks.main.upsert_report')
    @patch('check_flinks.main.Github')
    def test_edited_invalid_issue_signals_republish_only_after_quarantine(self, github, report):
        issue = FakeIssue(['active', '玄主'])
        github.return_value.get_repo.return_value.get_issue.return_value = issue
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'outputs'
            with patch.dict('os.environ', ISSUE_BODY='invalid', ISSUE_NUMBER='1', GITHUB_TOKEN='test',
                            GITHUB_REPOSITORY='org/links', GITHUB_OUTPUT=str(output)):
                with patch.object(issue, 'remove_from_labels', side_effect=RuntimeError), self.assertRaises(RuntimeError):
                    main()
                self.assertFalse(output.exists())
                main()
                self.assertEqual(output.read_text(), 'quarantined=true\n')
                self.assertEqual({label.name for label in issue.labels}, {'玄主', 'needs-fix'})

    def test_report_uses_configured_threshold_and_manual_review_notice(self):
        link = {
            'url': 'https://example.com/',
            'avg_delay': 0.2,
            'success_count': 3,
            'attempts': 5,
            'last_test': '2026-01-01 00:00:00',
        }
        avatar = dict(link, url='https://example.com/avatar.png')
        self.assertTrue(is_reachable(link, 3))
        self.assertIn('等待人工审核', generate_md_report(link, avatar, 3))
        self.assertIn('已阻止发布', generate_md_report(link, avatar, 4))


if __name__ == '__main__':
    unittest.main()
