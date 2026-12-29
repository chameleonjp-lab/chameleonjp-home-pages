"""Serve the verified Nail Studio build and forward previous bookmarks."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import stat
import subprocess
import time
from zipfile import ZipFile

NAME = REPO = 'my_nail_is'
OLD = 'nail_art'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
REDIRECT = ('''<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Nail Studio の移転先</title>
<link rel="canonical" href="''' + SITE + '''">
<script>location.replace("/''' + PREFIX + '''" + location.search + location.hash)</script>
</head><body><p>Nail Studio のアドレスが変わりました。</p>
<a href="/''' + PREFIX + '''">新しいページを開く</a></body></html>
''').encode('utf-8')
DESIGNS = ('winter', 'plaid', 'silk', 'tweed', 'dot', 'glass', 'flower', 'argyle', 'navy')
REQUIRED = {'index.html', 'style.css', 'studio.js', 'plan.html', 'book.json',
            'Salon_L.glb', 'Salon_R.glb', 'L.json', 'R.json', 'THREE-LICENSE.txt',
            'arts.webp', 'samples.webp', 'guide.mp4', 'guide.webp',
            'technique.mp4', 'technique.webp', 'film-controls.css'}
REQUIRED.update(f'sets/{design}{suffix}.webp' for design in DESIGNS for suffix in ('', '-small'))
REQUIRED.update(f'tips/{i}.webp' for i in range(25))
MAX_FILE = 8 * 1024 * 1024  # Each high-resolution hand is about 6.3 MiB.


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes())
    rev, files = pin['commit'], pin['files']
    if (not re.fullmatch('[a-f0-9]{40}', rev) or files.keys() != REQUIRED or
            any(not re.fullmatch('[a-f0-9]{64}', v) for v in files.values())):
        raise ValueError('Invalid Nail Studio manifest')
    return rev, files


def download(rev):
    return subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
        '--max-filesize', '25000000', '--max-time', '60',
        f'https://codeload.github.com/chameleonjp-lab/{REPO}/zip/{rev}'
    ], timeout=200)


def install(root, fetch=download):
    rev, files = manifest()
    data = {}
    source = f'{REPO}-{rev}/dist/'
    with ZipFile(BytesIO(fetch(rev))) as archive:
        for entry in archive.infolist():
            if not entry.filename.startswith(source) or entry.is_dir():
                continue
            key = entry.filename[len(source):]
            if (key not in files or key in data or entry.file_size > MAX_FILE or
                    stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError('Unexpected Nail Studio entry: ' + key)
            body = archive.read(entry)
            if sha256(body).hexdigest() != files[key]:
                raise ValueError('Nail Studio content mismatch: ' + key)
            data[key] = body
    if data.keys() != REQUIRED:
        raise ValueError('Incomplete Nail Studio archive')
    target = root / NAME
    target.mkdir()
    (target / 'sets').mkdir()
    (target / 'tips').mkdir()
    for key, body in data.items():
        (target / key).write_bytes(body)
    legacy = root / OLD
    legacy.mkdir()
    (legacy / 'index.html').write_bytes(REDIRECT)
    print('Staged Nail Studio', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: outside[k] for k in outside if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Nail Studio inventory or digest mismatch')
    old = {k: v for k, v in outside.items() if k.startswith(OLD + '/')}
    if old != {OLD + '/index.html': sha256(REDIRECT).hexdigest()}:
        raise ValueError('Unexpected legacy Nail Studio path or redirect')
    del outside[OLD + '/index.html']
    for key in actual:
        del outside[PREFIX + key]


def public_file(url):
    # The other games' 4 MB download limit is smaller than either Salon GLB.
    output = subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--max-filesize', str(MAX_FILE),
        '--max-time', '25', '-w', '\n%{http_code} %{content_type}', url
    ], timeout=30)
    body, info = output.rsplit(b'\n', 1)
    status, _, mime = info.partition(b' ')
    if status != b'200':
        raise ValueError('Unexpected status for ' + url)
    return body, mime.split(b';', 1)[0].strip().lower()


def verify_live(fetch=public_file):
    rev, files = manifest()
    types = {'.js': (b'application/javascript', b'text/javascript'),
             '.html': (b'text/html',), '.css': (b'text/css',)}
    pending = ['', *files, None]

    def address(path):
        return SITE.removesuffix(PREFIX) + OLD + '/' if path is None else SITE + path

    def matches(path):
        key = path or 'index.html'
        try:
            body, mime = fetch(address(path))
            if path is None:
                return mime == b'text/html' and body == REDIRECT
            return (mime in types.get(Path(key).suffix, (mime,)) and
                    sha256(body).hexdigest() == files[key])
        except (ValueError, OSError, subprocess.SubprocessError):
            return False

    for delay in (0, 6, 15, 30):
        time.sleep(delay)
        with ThreadPoolExecutor(4) as pool:
            pending = [p for p, ok in zip(pending, pool.map(matches, pending)) if not ok]
        if not pending:
            print('Verified Nail Studio', SITE, rev, len(files), 'files, root and previous URL')
            return
    raise ValueError('Nail Studio not current: ' + ', '.join(address(p) for p in pending))
