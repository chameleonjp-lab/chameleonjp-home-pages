"""Publish only the approved Oh My God runtime at /ohmygod/."""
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

NAME = 'ohmygod'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
MAX_FILE = 2 * 1024 * 1024
REQUIRED = {
    'index.html', 'css/game.css', 'js/game.js',
    'vendor/three/three.min.js', 'vendor/three/three-LICENSE.txt',
    *(f'assets/audio/actor-{i}.js' for i in range(1, 10)),
    *(f'assets/scenes/start-{i}.webp' for i in range(9)),
}


def unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError('Repeated entry in ohmygod.json')
    return fields


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes(), object_pairs_hook=unique)
    rev, files = pin['commit'], pin['files']
    if (set(pin) != {'commit', 'files'} or not re.fullmatch('[a-f0-9]{40}', rev) or
            files.keys() != REQUIRED or
            any(not re.fullmatch('[a-f0-9]{64}', v) for v in files.values())):
        raise ValueError('Invalid ohmygod release')
    return rev, files


def download(rev):
    return subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
        '--max-filesize', '33554432', '--max-time', '60',
        f'https://codeload.github.com/chameleonjp-lab/{NAME}/zip/{rev}'
    ], timeout=200)


def install(root, fetch=download):
    rev, files = manifest()
    source = f'{NAME}-{rev}/dist/'
    data = {}
    with ZipFile(BytesIO(fetch(rev))) as archive:
        for item in archive.infolist():
            if not item.filename.startswith(source) or item.is_dir():
                continue
            key = item.filename[len(source):]
            if (key not in files or key in data or item.file_size > MAX_FILE or
                    stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError('Unexpected ohmygod entry: ' + key)
            body = archive.read(item)
            if sha256(body).hexdigest() != files[key]:
                raise ValueError('Mismatched ohmygod content: ' + key)
            data[key] = body
    if data.keys() != REQUIRED:
        raise ValueError('Incomplete ohmygod archive')
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        dest = target / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
    print('Staged ohmygod', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: value for k, value in outside.items() if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Unexpected ohmygod inventory')
    for key in actual:
        del outside[PREFIX + key]


def public_file(url):
    output = subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--max-filesize', str(MAX_FILE),
        '--max-time', '25', '-w', '\\n%{http_code} %{content_type}', url
    ], timeout=30)
    body, info = output.rsplit(b'\n', 1)
    status, _, mime = info.partition(b' ')
    if status != b'200':
        raise ValueError('Unexpected status for ' + url)
    return body, mime.split(b';', 1)[0].strip().lower()


def verify_live(fetch=public_file):
    rev, files = manifest()
    types = {'.js': (b'application/javascript', b'text/javascript'),
             '.html': (b'text/html',), '.css': (b'text/css',),
             '.webp': (b'image/webp',), '.txt': (b'text/plain',)}
    pending = ['', *files]

    def matches(path):
        key = path or 'index.html'
        try:
            body, mime = fetch(SITE + path)
            return (mime in types.get(Path(key).suffix, (mime,)) and
                    sha256(body).hexdigest() == files[key])
        except (ValueError, OSError, subprocess.SubprocessError):
            return False

    for delay in (0, 6, 15, 30):
        time.sleep(delay)
        with ThreadPoolExecutor(4) as pool:
            pending = [p for p, ok in zip(pending, pool.map(matches, pending)) if not ok]
        if not pending:
            print('Verified ohmygod', SITE, rev, len(files), 'files and root')
            return
    raise ValueError('ohmygod not current: ' + ', '.join(SITE + p for p in pending))
