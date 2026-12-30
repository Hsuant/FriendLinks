import json
import os
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from config.friend_schema import normalize_entry, parse_issue_body
from config.settings import load
from generator.request import get_json
from generator.sync_site import public_site

VERSION = 'v1'
OUTPUT_DIR = Path(VERSION) / 'links'

def fetch_open_issues(repo, token, sort=None):
    issues = []
    page = 1
    while True:
        params = {'state': 'open', 'per_page': 100, 'page': page}
        if sort:
            params['sort'] = sort
        current = get_json(
            f'https://api.github.com/repos/{repo}/issues',
            params=params,
            token=token,
        )
        if not isinstance(current, list):
            raise RuntimeError(f'GitHub Issues 接口返回了非列表数据: {type(current).__name__}')
        issues.extend(current)
        if len(current) < params['per_page']:
            return issues
        page += 1


def _issue_labels(issue):
    return {
        label.get('name')
        for label in issue.get('labels', [])
        if isinstance(label, dict) and label.get('name')
    }


def _dedupe_key(link):
    parsed = urlsplit(link)
    host = (parsed.hostname or '').lower()
    if ':' in host:
        host = f'[{host}]'
    port = f':{parsed.port}' if parsed.port and parsed.port != 443 else ''
    path = parsed.path.rstrip('/')
    query = f'?{parsed.query}' if parsed.query else ''
    return f'{parsed.scheme.lower()}://{host}{port}{path}{query}'


def build_link_data(issues, cfg):
    issue_cfg = cfg['issues']
    active_label = issue_cfg['active_label']
    blocking_labels = set(issue_cfg.get('blocking_labels') or [])
    groups = list(issue_cfg.get('groups') or [])
    active_entries = []
    grouped_entries = {group: [] for group in groups}
    seen_links = set()

    for issue in issues:
        if issue.get('pull_request'):
            continue
        labels = _issue_labels(issue)
        if active_label not in labels or labels & blocking_labels:
            continue
        try:
            entry = normalize_entry(parse_issue_body(issue.get('body')))
        except ValueError as exc:
            raise ValueError(f'Issue #{issue.get("number", "unknown")} 配置无效: {exc}') from exc

        dedupe_key = _dedupe_key(entry['link'])
        if dedupe_key in seen_links:
            print(f'跳过重复友链: {entry["link"]}')
            continue
        seen_links.add(dedupe_key)
        active_entries.append(entry)
        for group in groups:
            if group in labels:
                grouped_entries[group].append(entry)

    return active_entries, grouped_entries
            

def write_outputs(output_dir, active_entries, grouped_entries, site):
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    outputs = {'active': active_entries}
    for group, entries in grouped_entries.items():
        if Path(group).name != group or group in ('', '.', '..', 'active', 'site'):
            raise ValueError(f'非法分组名: {group}')
        outputs[group] = entries

    (output_dir / 'site.json').write_text(json.dumps(site, ensure_ascii=False, indent=2), encoding='utf-8')
    for name, entries in outputs.items():
        path = output_dir / f'{name}.json'
        with path.open('w', encoding='utf-8') as file_obj:
            json.dump(
                {'version': VERSION, 'content': entries},
                file_obj,
                ensure_ascii=False,
                indent=2,
            )


def main():
    cfg = load()
    token = os.getenv('GITHUB_TOKEN')
    if not token:
        raise RuntimeError('缺少 GITHUB_TOKEN，拒绝使用匿名 API 生成友链')
    repo = cfg['issues'].get('repo') or os.getenv('GITHUB_REPOSITORY')
    if not repo:
        raise RuntimeError('请配置 issues.repo 或设置 GITHUB_REPOSITORY（owner/repo）')
    site = public_site(cfg['site'])
    site['issues_repo'] = repo
    issues = fetch_open_issues(repo, token, cfg['issues'].get('sort'))
    active_entries, grouped_entries = build_link_data(issues, cfg)
    write_outputs(OUTPUT_DIR, active_entries, grouped_entries, site)
    print(f'生成 {len(active_entries)} 条友链，分组文件 {len(grouped_entries)} 个')


if __name__ == '__main__':
    main()
