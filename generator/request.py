import time

import requests

from config.settings import load


def get_json(link, params=None, token=None):
    cfg = load()
    headers = {
        'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
        'User-Agent': 'FriendLinks-Generator',
    }
    if token:
        headers['Authorization'] = f'Bearer {token}'

    for attempt in range(3):
        response = requests.get(
            link,
            headers=headers,
            params=params,
            timeout=cfg['request']['timeout'],
            verify=cfg['request']['ssl'],
        )
        if response.status_code == 403 and response.headers.get('X-RateLimit-Remaining') == '0':
            reset_at = response.headers.get('X-RateLimit-Reset', 'unknown')
            raise RuntimeError(f'GitHub API rate limit exceeded; reset at {reset_at}')
        if response.status_code == 429 or 500 <= response.status_code < 600:
            if attempt < 2:
                retry_after = response.headers.get('Retry-After', '1')
                try:
                    wait_seconds = float(retry_after)
                except ValueError:
                    wait_seconds = 1
                time.sleep(min(max(wait_seconds, 1), 10))
                continue
        response.raise_for_status()
        return response.json()
