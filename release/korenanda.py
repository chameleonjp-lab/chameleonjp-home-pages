"""Publish only the pinned game files at /korenanda/."""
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

from kubitori import public_file

NAME = 'korenanda'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
REQUIRED = {
    'index.html', 'thumbnail.png', 'css/style.css', 'js/vendor/mp4-muxer.LICENSE',
    'js/vendor/mp4-muxer.js', 'data/quiz.js', 'data/messages.js', 'data/answers.js',
    'js/app.js', 'js/engine.js', 'js/i18n.js', 'js/sound.js', 'js/video.js',
    *(f'images/{i:02}.jpg' for i in range(1, 151)),
}


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes())
    rev, files = pin['commit'], pin['files']
    if (not re.fullmatch('[a-f0-9]{40}', rev) or files.keys() != REQUIRED or
            any(not re.fullmatch('[a-f0-9]{64}', v) for v in files.values())):
        raise ValueError('Invalid Korenanda manifest')
    return rev, files


def download(rev):
    return subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
        '--max-filesize', '25000000', '--max-time', '60',
        f'https://codeload.github.com/chameleonjp-lab/{NAME}/zip/{rev}'
    ], timeout=200)


def install(root, fetch=download):
    rev, files = manifest()
    data = {}
    with ZipFile(BytesIO(fetch(rev))) as archive:
        for key, digest in files.items():
            entry = archive.getinfo(f'{NAME}-{rev}/{key}')
            if (stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)
                    or entry.file_size > 4000000):
                raise ValueError('Unexpected Korenanda entry: ' + key)
            data[key] = archive.read(entry)
            if sha256(data[key]).hexdigest() != digest:
                raise ValueError('Korenanda content mismatch: ' + key)
    if (f'rel="canonical" href="{SITE}"'.encode() not in data['index.html']
            or f'name="twitter:image" content="{SITE}thumbnail.png"'.encode() not in data['index.html']):
        raise ValueError('Unexpected Korenanda URL')
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        path = target / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    print('Staged Korenanda', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: outside.pop(k) for k in list(outside) if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Korenanda inventory or digest mismatch')


def verify_live(fetch=public_file):
    rev, files = manifest()
    pending = ['', *files]
    types = {'.js': (b'application/javascript', b'text/javascript'), '.html': (b'text/html',),
             '.css': (b'text/css',), '.jpg': (b'image/jpeg',), '.png': (b'image/png',)}

    def check(path):
        key = path or 'index.html'
        try:
            body, mime = fetch(SITE + path)
            return mime in types.get(Path(key).suffix, (mime,)) and sha256(body).hexdigest() == files[key]
        except (ValueError, OSError, subprocess.SubprocessError):
            return False

    for pause in (0, 6, 15, 30):
        time.sleep(pause)
        with ThreadPoolExecutor(4) as pool:
            pending = [k for k, ok in zip(pending, pool.map(check, pending)) if not ok]
        if not pending:
            print('Verified Korenanda', SITE, rev, len(files), 'files and root')
            return
    raise ValueError('Korenanda not current: ' + ', '.join(SITE + k for k in pending))
