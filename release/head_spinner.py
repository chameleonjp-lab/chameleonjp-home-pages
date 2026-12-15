"""Publish only Head Spinner's tested main on https://chameleonjp.com/head_spinner/."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

REPO = 'chameleonjp-lab/head_spinner'
SITE = 'https://chameleonjp.com/head_spinner/'
ORIGIN = f'https://github.com/{REPO}.git'
REQUIRED = {'index.html', 'style.css', 'src/app.js', 'src/services.js',
            'assets/head.bin', 'assets/Anton-OFL.txt'}
REV = re.compile('[0-9a-f]{40}')
PATH = re.compile(r'(?:index\.html|style\.css|(?:assets|src)/(?:[a-zA-Z0-9_@-][a-zA-Z0-9_.@-]*/)*[a-zA-Z0-9_@-][a-zA-Z0-9_.@-]*\.(?:js|mjs|css|json|txt|woff2?|svg|png|webp|jpe?g|bin|glb|gltf|wav|ogg|mp3|m4a))')


def read(url):
    with urlopen(url, timeout=20) as response:
        if response.geturl() != url:
            raise ValueError('Unexpected redirect for ' + url)
        return response.read()


def live():
    try:
        data = json.loads(read(SITE + 'release.json?check=' + str(time.time_ns())))
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    if not REV.fullmatch(data['commit']):
        raise ValueError('Invalid live release')
    return data


def git(*args, cwd=None):
    return subprocess.check_output(['git', *args], cwd=cwd, timeout=90)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def verification_runs(head):
    if not REV.fullmatch(head):
        raise ValueError('Invalid revision')
    url = (f'https://api.github.com/repos/{REPO}/actions/workflows/verify.yml/runs'
           f'?branch=main&event=push&head_sha={head}&per_page=1')
    request = Request(url, headers={'Accept': 'application/vnd.github+json'})
    # Never put the token on a git command, a redirect or the public site.
    token = os.getenv('SPINNER_API_TOKEN')
    if token:
        request.add_unredirected_header('Authorization', 'Bearer ' + token)
    client = build_opener(NoRedirect())
    for attempt in range(3):
        try:
            with client.open(request, timeout=15) as response:
                return json.load(response)['workflow_runs']
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except OSError:
            if attempt == 2:
                raise
        time.sleep(5 * (attempt + 1))


def target():
    # Read the public head first. No repository token or game code is passed to the build.
    head = git('ls-remote', '--exit-code', ORIGIN, 'refs/heads/main').decode().split()[0]
    if not REV.fullmatch(head):
        raise ValueError('Invalid main')
    previous = live()
    if previous and previous['commit'] == head:
        return head, previous
    runs = verification_runs(head)
    if runs:
        run = runs[0]
        if (run['head_sha'] == head and run['head_branch'] == 'main'
                and run['head_repository']['id'] == 1497769097
                and run['path'] == '.github/workflows/verify.yml'
                and run['event'] == 'push' and run['conclusion'] == 'success'):
            return head, previous
    if previous:
        print('Main is not verified. Keeping the last published version.')
        return previous['commit'], previous
    raise ValueError('No verified Head Spinner revision available')


def collect(repo, sha):
    # Read regular Git blobs directly. Never execute a checkout, hook or game build script.
    listing = git('ls-tree', '-rz', sha, '--', 'index.html', 'style.css', 'src', 'assets', cwd=repo)
    files = {}
    for entry in listing.split(b'\0'):
        if not entry:
            continue
        meta, key = entry.decode().split('\t', 1)
        mode, kind, oid = meta.split()
        if mode not in ('100644', '100755') or kind != 'blob' or not PATH.fullmatch(key):
            raise ValueError('Unexpected release path or file type: ' + repr(key))
        data = git('cat-file', 'blob', oid, cwd=repo)
        if not data or b'chameleonjp-lab.github.io' in data:
            raise ValueError('Empty file or legacy link: ' + key)
        files[key] = data
    if not REQUIRED <= files.keys():
        raise ValueError('Missing runtime files')
    if (SITE.encode() not in files['index.html'] or SITE.encode() not in files['src/services.js']
            or b'https://chameleonjp.com/chameleonjp_lab/' not in files['src/services.js']):
        raise ValueError('Check the canonical and share URLs')
    return files


def package(sha, previous):
    with TemporaryDirectory() as temp:
        git('init', '--quiet', '--bare', temp)
        git('fetch', '--quiet', '--no-tags', '--depth=1', ORIGIN, sha, cwd=temp)
        if git('rev-parse', 'FETCH_HEAD', cwd=temp).decode().strip() != sha:
            raise ValueError('Unexpected revision')
        files = collect(temp, sha)
    hashes = {key: sha256(data).hexdigest() for key, data in files.items()}
    if previous and sha == previous['commit'] and hashes != previous['files']:
        raise ValueError('Existing release does not match the verified source')
    dest = Path('_site/head_spinner')
    dest.mkdir()
    for key, data in files.items():
        out = dest / key
        out.parent.mkdir(exist_ok=True, parents=True)
        out.write_bytes(data)
    manifest = json.dumps({'commit': sha, 'files': hashes}, sort_keys=True, indent=2) + '\n'
    (dest / 'release.json').write_text(manifest)
    digest = sha256(manifest.encode()).hexdigest()
    print('Head Spinner:', sha, len(files), 'files, manifest', digest)
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            print('digest=' + digest, file=output)


def verify(digest):
    # Verify the manifest against the build output, then all the public bytes.
    for delay in (0, 5, 10, 15, 30, 45, 60):
        time.sleep(delay)
        suffix = '?verify=' + str(time.time_ns())
        try:
            raw = read(SITE + 'release.json' + suffix)
            if sha256(raw).hexdigest() != digest:
                continue
            release = json.loads(raw)
            for path, expected in release['files'].items():
                url = SITE + ('' if path == 'index.html' else path)
                if sha256(read(url + suffix)).hexdigest() != expected:
                    print('Waiting for', path)
                    break
            else:
                print('Verified', SITE, release['commit'], len(release['files']), 'files')
                return
        except OSError as exc:
            print('Waiting for Pages:', exc)
    raise ValueError('Published game does not match the build')


if __name__ == '__main__':
    if sys.argv[1] == 'verify':
        verify(sys.argv[2])
    else:
        sha, previous = target()
        if sys.argv[1] == 'package':
            package(sha, previous)
        elif sys.argv[1] == 'watch':
            changed = not previous or sha != previous['commit']
            print('Verified version:', sha, 'publish:', changed)
            with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
                print('changed=' + str(changed).lower(), file=output)
        else:
            raise ValueError('Unknown operation')
