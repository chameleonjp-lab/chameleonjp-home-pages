"""Authenticated, read-only GitHub checks for the Irregular release."""
import base64
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import IncompleteRead
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

GAME = 'chameleonjp-lab/irregular'
HOME = 'chameleonjp-lab/chameleonjp-home-pages'
BACKOFF = (3, 9, 27)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def revision(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{40}', value):
        raise ValueError('Invalid revision')
    return value


def retry_after(error, delay):
    headers = error.headers
    limited = error.code == 403 and (
        headers.get('X-RateLimit-Remaining') == '0' or 'Retry-After' in headers
        or 'rate limit' in str(error.reason).lower())
    if not limited and error.code not in (408, 429, 500, 502, 503, 504):
        return None
    retry = headers.get('Retry-After')
    if retry:
        if retry.isdecimal():
            delay = max(delay, int(retry))
        else:
            delay = max(delay, (parsedate_to_datetime(retry) - datetime.now(timezone.utc)).total_seconds())
    if headers.get('X-RateLimit-Remaining') == '0' and headers.get('X-RateLimit-Reset'):
        delay = max(delay, int(headers['X-RateLimit-Reset']) - time.time() + 1)
    # Never hammer the endpoint or wait beyond the job's bounded retry budget.
    return delay if delay <= 60 else None


def get(repo, path):
    if repo not in (GAME, HOME) or not path.startswith('/'):
        raise ValueError('Unexpected GitHub request')
    token = os.environ.get('GH_TOKEN')
    if not token:
        raise RuntimeError('GH_TOKEN is required for GitHub API checks')
    req = Request('https://api.github.com/repos/' + repo + path,
                  headers={'Accept': 'application/vnd.github+json', 'Authorization': 'Bearer ' + token})
    opener = build_opener(NoRedirect())
    for delay in (*BACKOFF, None):
        try:
            with opener.open(req, timeout=15) as response:
                return json.load(response)
        except HTTPError as error:
            error.close()
            if delay is None or (delay := retry_after(error, delay)) is None:
                raise
            reason = f'HTTP {error.code}'
        except (URLError, TimeoutError, ConnectionError, IncompleteRead) as error:
            if delay is None:
                raise
            reason = type(error).__name__
        print(f'GitHub GET {path}: {reason}, retrying in {delay:.0f}s', file=sys.stderr, flush=True)
        time.sleep(delay)


def api(path):
    return get(GAME, path)


def head(read=api):
    return revision(read('/git/ref/heads/main')['object']['sha'])


def merged_head(read=api, *, current=None):
    current = head(read) if current is None else revision(current)
    for pr in read(f'/commits/{current}/pulls'):
        base = pr['base']
        if (base['repo']['id'] == 1507705828 and base['ref'] == 'main'
                and pr.get('merged_at') and pr['merge_commit_sha'] == current):
            return current
    return None


def probe():
    current = head()
    pin = get(HOME, '/contents/release/irregular.json?ref=gh-pages')
    published = revision(json.loads(base64.b64decode(pin['content']))['commit'])
    print('Irregular main', current, 'gh-pages', published)
    if current == published:
        return
    if merged_head(current=current) != current:
        raise ValueError('Irregular main does not match a PR merged into main')
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as out:
        print('merge=' + current, file=out)


def pin_blob(home):
    # Compare every byte of the release manifest, including the game revision and asset hashes.
    return revision(get(HOME, '/contents/release/irregular.json?ref=' + revision(home))['sha'])


def confirm(home):
    """Follow a superseding Pages build only if it carries exactly the same game."""
    initial = revision(home)
    for _ in range(90):
        path = '/actions/workflows/pages.yml/runs?branch=gh-pages&head_sha=' + home + '&per_page=5'
        runs = get(HOME, path)['workflow_runs']
        run = next((r for r in runs if r['head_sha'] == home and r['head_branch'] == 'gh-pages'
                    and r['event'] in ('push', 'workflow_dispatch')), None)
        if run and run['status'] == 'completed':
            url = run['html_url']
            print('Pages', url, run['conclusion'])
            if run['conclusion'] not in ('success', 'cancelled'):
                raise RuntimeError('Pages build or deployment failed: ' + url)
            if run['conclusion'] == 'success':
                jobs = get(HOME, f"/actions/runs/{int(run['id'])}/jobs")['jobs']
                if any(j['name'].startswith('Verify Head Spinner release ') and j['conclusion'] == 'success'
                       for j in jobs):
                    return
            # The site rejects stale uploads. A concurrent gh-pages push can take over
            # after we pin the game but before Pages activates our package.
            latest = revision(get(HOME, '/git/ref/heads/gh-pages')['object']['sha'])
            if latest == home:
                raise RuntimeError('Pages completed without successful live verification: ' + url)
            if pin_blob(initial) != pin_blob(latest):
                raise RuntimeError('Different Irregular manifest on the newer Pages revision')
            print('Following the identical Irregular manifest on', latest, flush=True)
            home = latest
            continue
        time.sleep(10)
    raise TimeoutError('No completed Pages verification for ' + home)


if __name__ == '__main__':
    if sys.argv[1:] == ['probe']:
        probe()
    elif sys.argv[1:] == ['head']:
        print(head())
    elif len(sys.argv) == 3 and sys.argv[1] == 'confirm':
        confirm(sys.argv[2])
    else:
        raise SystemExit('Expected probe, head or confirm HOME_SHA')
