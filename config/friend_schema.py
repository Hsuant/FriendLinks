import json
import re
from urllib.parse import urlsplit

JSON_BLOCK = re.compile(r'```json\s*(.*?)\s*```', re.IGNORECASE | re.DOTALL)
REQUIRED_FIELDS = ('title', 'link', 'avatar', 'descr')
OPTIONAL_FIELDS = ('topimg', 'tag', 'color')
FIELD_LIMITS = {'title': 100, 'descr': 500, 'tag': 200, 'color': 50}


def parse_issue_body(body):
    if not isinstance(body, str):
        raise ValueError('Issue 正文不是字符串')
    match = JSON_BLOCK.search(body)
    if not match:
        raise ValueError('未找到 ```json 代码块')
    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise ValueError(f'JSON 解析失败: {exc.msg}') from exc
    if not isinstance(data, dict):
        raise ValueError('友链配置必须是 JSON 对象')
    return data


def validate_https_syntax(url, field='URL'):
    if not isinstance(url, str) or not url or len(url) > 2048 or any(char.isspace() for char in url):
        raise ValueError(f'{field} 必须是长度不超过 2048 的非空字符串')
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f'{field} 不是有效的 HTTPS 地址') from exc
    if parsed.scheme.lower() != 'https' or not parsed.hostname:
        raise ValueError(f'{field} 必须是有效的 HTTPS 地址')
    if port == 0:
        raise ValueError(f'{field} 端口无效')
    if parsed.username or parsed.password:
        raise ValueError(f'{field} 不允许包含 URL 凭据')
    return url


def normalize_entry(raw):
    if not isinstance(raw, dict):
        raise ValueError('友链配置必须是 JSON 对象')
    missing = [field for field in REQUIRED_FIELDS if field not in raw]
    if missing:
        raise ValueError(f'缺少必填字段: {", ".join(missing)}')

    entry = {}
    for field in REQUIRED_FIELDS + OPTIONAL_FIELDS:
        value = raw.get(field, '')
        if not isinstance(value, str):
            raise ValueError(f'{field} 必须是字符串')
        entry[field] = value.strip()

    for field in REQUIRED_FIELDS:
        if not entry[field]:
            raise ValueError(f'{field} 不能为空')
    for field, limit in FIELD_LIMITS.items():
        if len(entry[field]) > limit:
            raise ValueError(f'{field} 超出长度限制 {limit}')
    for field in ('link', 'avatar'):
        validate_https_syntax(entry[field], field)
    if entry['topimg']:
        validate_https_syntax(entry['topimg'], 'topimg')
    return entry
