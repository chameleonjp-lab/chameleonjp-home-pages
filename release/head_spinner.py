"""Publish only Head Spinner's tested main on https://chameleonjp.com/head_spinner/."""
from concurrent.futures import ThreadPoolExecutor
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
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPO = 'chameleonjp-lab/head_spinner'
SITE = 'https://chameleonjp.com/head_spinner/'
ORIGIN = f'https://github.com/{REPO}.git'
REQUIRED = {'index.html', 'style.css', 'src/app.js', 'src/game.js', 'src/services.js',
            'assets/head.bin', 'assets/Anton-OFL.txt'}
REV = re.compile('[0-9a-f]{40}')
PATH = re.compile(r'(?:index\.html|style\.css|(?:assets|src)/(?:[a-zA-Z0-9_@-][a-zA-Z0-9_.@-]*/)*[a-zA-Z0-9_@-][a-zA-Z0-9_.@-]*\.(?:js|mjs|css|json|txt|woff2?|svg|png|webp|jpe?g|bin|glb|gltf|wav|ogg|mp3|m4a))')


def read(url):
    with build_opener(NoRedirect()).open(url, timeout=20) as response:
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


def main_head():
    # Read the public head first. No repository token or game code is passed to the build.
    head = git('ls-remote', '--exit-code', ORIGIN, 'refs/heads/main').decode().split()[0]
    if not REV.fullmatch(head):
        raise ValueError('Invalid main')
    return head


def verified_head():
    head = main_head()
    runs = verification_runs(head)
    if runs:
        run = runs[0]
        if (run['head_sha'] == head and run['head_branch'] == 'main'
                and run['head_repository']['id'] == 1497769097
                and run['path'] == '.github/workflows/verify.yml'
                and run['event'] == 'push' and run['conclusion'] == 'success'):
            return head
    raise ValueError('Latest main lacks a successful push verification')


def target():
    return verified_head(), live()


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


def verify_view(digest, suffix):
    raw = read(SITE + 'release.json' + suffix)
    if sha256(raw).hexdigest() != digest:
        return False
    release = json.loads(raw)
    files = release['files']
    if not REV.fullmatch(release['commit']) or not REQUIRED <= files.keys() or not all(map(PATH.fullmatch, files)):
        raise ValueError('Unexpected manifest')

    # Check the same cache keys as the module map in addition to the raw
    # Git paths. Never follow an arbitrary URL extracted from the document.
    html = read(SITE + 'index.html' + suffix)
    if sha256(html).hexdigest() != files['index.html']:
        return False
    paths = [(key + suffix, digest) for key, digest in files.items() if key != 'index.html']
    paths.append((suffix, files['index.html']))
    if b'data-spinner-modules' in html:
        tail = '&' + suffix[1:] if suffix else ''
        for key, digest in files.items():
            if not key.endswith(('.js', '.css')):
                continue
            if not re.fullmatch('[a-f0-9]{64}', digest):
                raise ValueError('Invalid asset digest')
            path = key + '?v=' + digest
            if path.encode() not in html:
                return False
            paths.append((path + tail, digest))

    def matches(item):
        path, digest = item
        return sha256(read(SITE + path)).hexdigest() == digest

    with ThreadPoolExecutor(max_workers=4) as pool:
        valid = all(pool.map(matches, paths))
    if valid:
        print('Verified', 'refresh' if suffix else 'ordinary', release['commit'], len(files), 'files and root')
    return valid


def verify(digest):
    for delay in (0, 5, 10, 15, 30, 45, 60):
        time.sleep(delay)
        try:
            if verify_view(digest, '?verify=' + str(time.time_ns())) and verify_view(digest, ''):
                return
        except OSError as exc:
            print('Waiting for Pages:', exc)
    raise ValueError('Published game does not match the build')


if __name__ == '__main__':
    if sys.argv[1] == 'verify':
        verify(sys.argv[2])
        # The Pages post-deployment step also covers direct site pushes.
        # Keep independent scheduled spinner updates on their existing path.
        if os.environ.get('GITHUB_EVENT_NAME') == 'push' and os.environ.get('GITHUB_REF') == 'refs/heads/gh-pages':
            import amayadori
            import usagi
            import kubitori
            import amayadori_lab
            kubitori.verify_live(story=True)
            amayadori_lab.verify_live()
            amayadori.verify_live()
            usagi.verify_live()
            import usagi_lab
            usagi_lab.verify_live()
        elif os.environ.get('GITHUB_REF') == 'refs/heads/gh-pages':
            import canonical
            canonical.verify_live()
        # Irregular updates can also arrive via workflow_dispatch.
        if os.environ.get('GITHUB_REF') == 'refs/heads/gh-pages':
            import input_pages
            from kubitori import public_file
            input_pages.verify_live(public_file)
            import korenanda
            import hashigo
            korenanda.verify_live()
            hashigo.verify_live()
            import nail_art
            nail_art.verify_live()
            import sruatnec
            sruatnec.verify_live()
            import joya
            joya.verify_live()
            import pdca
            pdca.verify_live()
            import ohmygod
            ohmygod.verify_live()
            import santa
            santa.verify_live()
            import irregular
            irregular.verify_live()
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
