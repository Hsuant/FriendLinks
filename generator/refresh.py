import json
import os
import re

from config.settings import load


def _enabled(variable, settings, default):
    value = os.getenv(variable, '').strip() or settings.get('enabled', default)
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.lower() in ('true', 'false'):
        return value.lower() == 'true'
    raise ValueError(f'{variable} 对应的开关必须为 true 或 false')


def _repository(settings, variable, name):
    repo = os.getenv(variable, '').strip() or settings.get('repo')
    if repo in (None, ''):
        repo = f"{os.getenv('GITHUB_REPOSITORY_OWNER', '')}/{name}"
    if (not isinstance(repo, str) or not re.fullmatch(r'[\w-]+/[\w.-]+', repo)
            or repo.split('/')[1] in ('.', '..')):
        raise ValueError(f'{variable} 对应的仓库地址必须为 owner/repo')
    return repo


def refresh_targets(config):
    refresh = config.get('refresh', {})
    if not _enabled('ENABLE_REFRESH', refresh, False):
        return []

    targets = []
    for key, name, workflow in (
        ('friend_link_status', 'FriendLinkStatus', 'check_friend_links.yml'),
        ('feedglide', 'FeedGlide', 'friend_circle_lite.yml'),
    ):
        settings = refresh.get(key, {})
        if not _enabled(f'REFRESH_{key.upper()}', settings, True):
            continue
        repo = _repository(settings, f'{key.upper()}_REPO', name)
        targets.append({'repo': repo, 'workflow': workflow})
    return targets


def main():
    config = load()
    cdn_repo = _repository(config.get('cdn', {}), 'CDN_REPO', 'CDN')
    targets = refresh_targets(config)
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        print('cdn_repo=' + cdn_repo, file=output)
        if targets:
            print('targets=' + json.dumps(targets), file=output)


if __name__ == '__main__':
    main()
