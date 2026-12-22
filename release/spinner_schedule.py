"""Release handoff for Home's fixed Head Spinner lane; no deployment commands."""
from hashlib import sha256
import json
import os
import re
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

import head_spinner as spinner
from lab_source import counts_due

HOME_URL = 'https://github.com/chameleonjp-lab/chameleonjp-home-pages.git'
HOME_BRANCH = 'refs/heads/gh-pages'
HOME_API = 'https://api.github.com/repos/chameleonjp-lab/chameleonjp-home-pages/'
DIGEST = re.compile('[0-9a-f]{64}')
VERIFY_PREFIX = 'Verify Head Spinner release '
PENDING = {'queued', 'in_progress', 'requested', 'waiting', 'pending'}


def rev(value):
    if not isinstance(value, str) or not spinner.REV.fullmatch(value):
        raise ValueError('Invalid release revision')
    return value


def ref_head(origin, expected_ref):
    sha, ref = spinner.git('ls-remote', '--exit-code', origin, expected_ref).decode().split()
    if ref != expected_ref:
        raise ValueError('Unexpected release branch')
    return rev(sha)


def game_head():
    # The fixed Home main packager does not export main_head().
    return ref_head(spinner.ORIGIN, 'refs/heads/main')


def home_head():
    return ref_head(HOME_URL, HOME_BRANCH)


def receipt_key(game, home, manifest):
    rev(game)
    rev(home)
    if not isinstance(manifest, str) or not DIGEST.fullmatch(manifest):
        raise ValueError('Invalid manifest digest')
    return sha256(f'{game}\n{home}\n{manifest}\n'.encode()).hexdigest()


def live_receipt(game):
    # The previous watcher reads this same exact canonical static file. No play requests.
    try:
        raw = spinner.read(spinner.SITE + 'release.json?check=' + str(time.time_ns()))
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    record = json.loads(raw)
    if rev(record['commit']) != game:
        return None
    return sha256(raw).hexdigest()


def home_api(path):
    request = Request(HOME_API + path, headers={'Accept': 'application/vnd.github+json'})
    token = os.environ.get('SPINNER_API_TOKEN')
    if token:
        request.add_unredirected_header('Authorization', 'Bearer ' + token)
    with build_opener(spinner.NoRedirect()).open(request, timeout=15) as response:
        return json.load(response)


def successful_pages_runs(home):
    # Successful no-op runs can push the actual verification off the first page.
    size = 20
    page = 1
    while True:
        query = urlencode({'branch': 'gh-pages', 'head_sha': home, 'status': 'success',
                           'per_page': size, 'page': page})
        data = home_api('actions/workflows/pages.yml/runs?' + query)
        runs = data['workflow_runs']
        total = data['total_count']
        offset = (page - 1) * size
        if (not isinstance(runs, list) or type(total) is not int
                or len(runs) != min(size, total - offset)):
            raise ValueError('Incomplete Pages run list')
        yield from runs
        if page * size >= total:
            return
        page += 1


def has_public_receipt(game, home, manifest):
    expected = VERIFY_PREFIX + receipt_key(game, home, manifest)
    for run in successful_pages_runs(home):
        if (run.get('head_sha') != home or run.get('head_branch') != 'gh-pages'
                or run.get('path') != '.github/workflows/pages.yml'
                or run.get('event') not in {'push', 'workflow_dispatch'}
                or run.get('status') != 'completed' or run.get('conclusion') != 'success'):
            continue
        run_id = run['id']
        if type(run_id) is not int or run_id <= 0:
            raise ValueError('Invalid Pages run ID')
        jobs = home_api(f'actions/runs/{run_id}/jobs?per_page=30')['jobs']
        if not isinstance(jobs, list):
            raise ValueError('Invalid Pages job list')
        if any(job.get('name') == expected and job.get('status') == 'completed'
               and job.get('conclusion') == 'success' for job in jobs):
            return True
    return False


def verification(head, runs):
    if not isinstance(runs, list):
        raise ValueError('Invalid Head Spinner verification list')
    if not runs:
        return 'pending'
    run = runs[0]
    if (run.get('head_sha') != head or run.get('head_branch') != 'main'
            or (run.get('head_repository') or {}).get('id') != 1497769097
            or run.get('path') != '.github/workflows/verify.yml' or run.get('event') != 'push'):
        raise ValueError('Wrong Head Spinner verification identity')
    status, result = run.get('status'), run.get('conclusion')
    if status in PENDING and result is None:
        return 'pending'
    if status == 'completed' and result == 'success':
        return 'success'
    raise ValueError('Head Spinner push verification did not succeed')


def current(game, home):
    rev(game)
    rev(home)
    return game_head() == game and home_head() == home


def wait_for_pair(game, home, delays):
    for delay in delays:
        if delay:
            time.sleep(delay)
        if not current(game, home):
            return 'stale'
        if verification(game, spinner.verification_runs(game)) == 'success':
            return 'ready' if current(game, home) else 'stale'
    return 'pending'


def plan(event, ref, checkout, wanted_game='', wanted_home='', delays=(0, 5, 10, 15, 20)):
    if event == 'watch':
        game, home = game_head(), home_head()
        delays = (0,)
    elif ref != HOME_BRANCH or event not in {'push', 'workflow_dispatch'}:
        raise ValueError('Unexpected Pages release event or ref')
    elif event == 'push':
        game, home = game_head(), rev(checkout)
    else:
        if not wanted_game and not wanted_home:
            return 'legacy-unpinned', '', ''
        game, home = rev(wanted_game), rev(wanted_home)
        if rev(checkout) != home:
            return 'stale', game, home
    outcome = wait_for_pair(game, home, delays)
    if outcome != 'ready':
        return outcome, game, home
    manifest = live_receipt(game)
    published = manifest is not None and has_public_receipt(game, home, manifest)
    if published and event in {'watch', 'workflow_dispatch'} and counts_due():
        published = False
    if not current(game, home):
        return 'stale', game, home
    return ('already-verified' if published else 'ready'), game, home


def outputs(**values):
    with open(os.environ['GITHUB_OUTPUT'], 'a') as dest:
        for name, value in values.items():
            print(f'{name}={value}', file=dest)


def command(mode):
    game = os.environ.get('EXPECTED_GAME_SHA', '')
    home = os.environ.get('EXPECTED_HOME_SHA', '')
    if mode in {'watch', 'plan'}:
        event = 'watch' if mode == 'watch' else os.environ['GITHUB_EVENT_NAME']
        outcome, game, home = plan(event, os.environ['GITHUB_REF'], os.environ['GITHUB_SHA'], game, home)
        print(f'Head Spinner release handoff: {outcome}')
        outputs(ready=str(outcome == 'ready').lower(), game=game, home=home)
    elif mode == 'package':
        outcome = wait_for_pair(game, home, (0,))
        if outcome == 'pending':
            print('Head Spinner verification pending before packaging; retry on the next check')
            return
        if outcome != 'ready':
            raise ValueError('Release pair changed before packaging')
        spinner.package(game, spinner.live())
    elif mode == 'check-pair':
        outcome = wait_for_pair(game, home, (0,))
        ready = outcome == 'ready'
        print('Head Spinner upload handoff:', outcome)
        manifest = os.environ.get('EXPECTED_MANIFEST_DIGEST', '')
        outputs(ready=str(ready).lower(), receipt=receipt_key(game, home, manifest) if ready else '')
    else:
        raise ValueError('Unknown release handoff operation')


if __name__ == '__main__':
    command(sys.argv[1])
