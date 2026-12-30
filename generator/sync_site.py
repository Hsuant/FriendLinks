from html import escape
from pathlib import Path

import yaml

from config.friend_schema import normalize_entry, validate_https_syntax
from config.settings import load

START = '<!-- site:start -->'
END = '<!-- site:end -->'

SITE_FIELDS = {
    'title': '站名', 'descr': '简介', 'link': '首页', 'avatar': '头像',
    'links': '友链页', 'rss': 'RSS', 'subscribe_url': '邮箱订阅',
}


def public_site(site):
    entry = normalize_entry(site)
    result = {}
    for key in SITE_FIELDS:
        if key in ('title', 'descr'):
            if len(entry[key].splitlines()) != 1:
                raise ValueError(f'site.{key} 必须是单行文本')
            result[key] = entry[key]
            continue
        url = site.get(key)
        if key in ('rss', 'subscribe_url') and url in (None, ''):
            continue
        validate_https_syntax(url, f'site.{key}')
        if any(char in url for char in '<>|'):
            raise ValueError(f'site.{key} 包含未编码的特殊字符')
        result[key] = url
    return result


def render_site(site):
    rows = ['| 项目 | 内容 |', '| --- | --- |']
    for key, value in public_site(site).items():
        if key in ('title', 'descr'):
            text = escape(value, quote=False).replace('|', r'\|')
        else:
            text = f'<{value}>'
        rows.append(f'| {SITE_FIELDS[key]} | {text} |')
    return rows


def sync(root, site):
    rows = render_site(site)
    changes = {}
    for path in (root / 'README.md', root / '.github/ISSUE_TEMPLATE/template_friend.yaml'):
        original = path.read_bytes().decode('utf-8')
        lines = original.splitlines(keepends=True)
        markers = [(i, line.strip()) for i, line in enumerate(lines) if line.strip() in (START, END)]
        if [marker for _, marker in markers] != [START, END]:
            raise ValueError(f'{path} 必须有且仅有一对顺序正确的本站信息标记')
        start, end = (i for i, _ in markers)
        indent, newline = lines[start].split(START)
        lines[start + 1:end] = [indent + row + newline for row in rows]
        updated = ''.join(lines)
        if path.suffix == '.yaml':
            yaml.safe_load(updated)
        if updated != original:
            changes[path] = updated

    for path, updated in changes.items():
        path.write_bytes(updated.encode('utf-8'))
        print(f'已同步 {path.name}')


if __name__ == '__main__':
    sync(Path(__file__).resolve().parents[1], load()['site'])
