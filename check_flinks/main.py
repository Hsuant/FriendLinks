import ipaddress
import os
import socket
import time
from datetime import datetime
from urllib.parse import urljoin, urlsplit

import requests
from github import Github

from config.friend_schema import normalize_entry, parse_issue_body, validate_https_syntax
from config.settings import load

REPORT_MARKER = '友链状态检测报告'
ACTIVE_LABEL = 'active'
LEGACY_ACTIVATE_LABEL = 'activate'
NEEDS_FIX_LABEL = 'needs-fix'
REDIRECT_STATUSES = {301, 302, 303, 307, 308}

def resolve_public_addresses(hostname, port, resolver=socket.getaddrinfo):
    try:
        infos = resolver(hostname, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError(f'域名解析失败: {hostname}') from exc

    addresses = set()
    for info in infos:
        address = str(info[4][0]).split('%', 1)[0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError as exc:
            raise ValueError(f'域名解析到非法地址: {hostname}') from exc
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global:
            raise ValueError(f'禁止访问非公网地址: {hostname}')
        addresses.add(str(ip))
    if not addresses:
        raise ValueError(f'域名没有可用地址: {hostname}')
    return addresses


def validate_public_url(url, resolver=socket.getaddrinfo, field='URL'):
    validate_https_syntax(url, field)
    parsed = urlsplit(url)
    port = parsed.port or 443
    resolve_public_addresses(parsed.hostname, port, resolver)
    return url


def validate_issue_config(config):
    entry = normalize_entry(config)
    return {'link': entry['link'], 'avatar': entry['avatar']}

class LinkTester:
    """链接测试器"""
    def __init__(self, cfg=None, resolver=socket.getaddrinfo):
        cfg = cfg or load()
        options = cfg['check_links']
        if not cfg['request'].get('ssl', True):
            raise ValueError('request.ssl 必须为 true，检测器不会关闭证书校验')
        self.timeout = options['timeout']
        self.attempts = options['attempts']
        self.interval = options['interval_seconds']
        self.max_redirects = options['max_redirects']
        self.resolver = resolver
        self.session = requests.Session()
        self.session.verify = True
        self.session.trust_env = False
        self.headers = {
            'User-Agent': 'FriendLinks-Checker/2.0'
        }

    def _request_once(self, url):
        current = validate_public_url(url, self.resolver)
        for redirect_count in range(self.max_redirects + 1):
            response = self.session.get(
                current,
                timeout=self.timeout,
                headers=self.headers,
                allow_redirects=False,
                stream=True,
            )
            try:
                if response.status_code in REDIRECT_STATUSES and response.headers.get('location'):
                    if redirect_count >= self.max_redirects:
                        raise ValueError('重定向次数超过限制')
                    current = validate_public_url(
                        urljoin(current, response.headers['location']),
                        self.resolver,
                    )
                    continue
                if 200 <= response.status_code < 300:
                    return True, ''
                return False, f'HTTP {response.status_code}'
            finally:
                response.close()
        return False, '重定向次数超过限制'

    def test_endpoint(self, url):
        results = []
        total_delay = 0
        success_count = 0
        last_error = ''
        for attempt in range(self.attempts):
            start_time = time.monotonic()
            try:
                ok, error = self._request_once(url)
            except Exception as exc:
                ok, error = False, str(exc)
            delay = round(time.monotonic() - start_time, 2)
            if ok:
                success_count += 1
                results.append(("✅ 成功", delay))
            else:
                last_error = error
                results.append(("❌ 失败", delay))
            total_delay += delay
            if attempt < self.attempts - 1:
                time.sleep(self.interval)

        return {
            "url": url,
            "results": results,
            "attempts": self.attempts,
            "success_count": success_count,
            "avg_delay": round(total_delay / self.attempts, 2),
            "last_test": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "error": last_error,
        }

def is_reachable(result, required_successes):
    return result['success_count'] >= required_successes


def generate_md_report(link_data, avatar_data, required_successes=3):
    total_tests = 2
    success_tests = int(is_reachable(link_data, required_successes))
    success_tests += int(is_reachable(avatar_data, required_successes))

    table_rows = []
    for data, label in ((link_data, 'link'), (avatar_data, 'avatar')):
        ok = is_reachable(data, required_successes)
        attempts = data.get('attempts', 5)
        row = [
            data['url'],
            label,
            '✅ 可连接' if ok else '❌ 不可达',
            f"{data['avg_delay']}s",
            data['success_count'],
            attempts - data['success_count'],
            data['last_test'],
        ]
        table_rows.append("| " + " | ".join(map(str, row)) + " |")

    result_line = (
        "✅ **自动检测通过，等待人工审核**\n\n"
        "> 自动检测只验证链接和头像可达性；仍需维护者审核并添加 `active` 与分组标签后才会发布。"
        if success_tests == total_tests
        else "❌ **存在不可达链接，已阻止发布**"
    )
    return f"""# 友链状态检测报告
**检测时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**检测结果**: 共检测 {total_tests} 个链接，{success_tests} 个成功，{total_tests - success_tests} 个失败

## 所有链接状态
| URL | 类型 | 状态 | 平均延迟 | 成功次数 | 失败次数 | 最后检测时间 |
|-----|------|------|----------|---------|---------|--------------|
{chr(10).join(table_rows)}

{result_line}"""


def generate_error_report(error):
    return f"""# 友链状态检测报告
**检测时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

❌ **友链配置无效，已阻止发布**

> {error}
>
> 请按模板修正 Issue 内容；修改后会自动重新检测。"""


def upsert_report(issue, report_content):
    for comment in issue.get_comments():
        if REPORT_MARKER in comment.body:
            comment.edit(report_content)
            return
    issue.create_comment(report_content)
    

def quarantine_issue(issue):
    current = {label.name for label in issue.labels}
    for label in (ACTIVE_LABEL, LEGACY_ACTIVATE_LABEL):
        if label in current:
            issue.remove_from_labels(label)


def update_labels(issue, is_all_ok):
    current = {label.name for label in issue.labels}
    for label in (ACTIVE_LABEL, LEGACY_ACTIVATE_LABEL):
        if label in current:
            issue.remove_from_labels(label)
            current.remove(label)
    if is_all_ok:
        if NEEDS_FIX_LABEL in current:
            issue.remove_from_labels(NEEDS_FIX_LABEL)
    elif NEEDS_FIX_LABEL not in current:
        issue.add_to_labels(NEEDS_FIX_LABEL)
    

def required_env(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f'缺少必要环境变量: {name}')
    return value


def main():
    issue_body = os.getenv('ISSUE_BODY') or ''
    gh_token = required_env('GITHUB_TOKEN')
    repo_name = required_env('GITHUB_REPOSITORY')
    issue_num = int(required_env('ISSUE_NUMBER'))
    
    github = Github(gh_token)
    repo = github.get_repo(repo_name)
    issue = repo.get_issue(issue_num)
    quarantine_issue(issue)
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write('quarantined=true\n')
    issue = repo.get_issue(issue_num)

    try:
        config = validate_issue_config(parse_issue_body(issue_body))
    except ValueError as exc:
        upsert_report(issue, generate_error_report(exc))
        update_labels(issue, False)
        print(f'友链配置无效: {exc}')
        return

    tester_cfg = load()
    tester = LinkTester(tester_cfg)
    link_result = tester.test_endpoint(config['link'])
    avatar_result = tester.test_endpoint(config['avatar'])
    
    required_successes = tester_cfg['check_links']['required_successes']
    report_content = generate_md_report(link_result, avatar_result, required_successes)
    
    
    upsert_report(issue, report_content)
    
    passed = (
        is_reachable(link_result, required_successes)
        and is_reachable(avatar_result, required_successes)
    )
    update_labels(issue, passed)
    print('自动检测通过，等待人工审核' if passed else '自动检测未通过，已阻止发布')

if __name__ == "__main__":
    main()
