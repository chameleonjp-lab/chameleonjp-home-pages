"""Publish only the pinned game files at /100m_hashigo/."""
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

NAME = '100m_hashigo'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
REQUIRED = {'index.html', 'assets/home.jpg', 'css/style.css', 'js/home.js', 'js/main.js', 'js/share.js',
            'js/core/physics.js', 'js/messages.js', 'js/quality.js', 'js/lib/three.min.js'}
RUNTIME = re.compile(r'(?:assets/[\w/-]+\.(?:glb|jpg|svg|webp|png|woff)|licenses/[\w-]+\.txt|'
                     r'js/[\w/-]+(?:\.min)?\.js|css/style\.css|index\.html)')


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes())
    rev, files = pin['commit'], pin['files']
    if (not re.fullmatch('[a-f0-9]{40}', rev) or not REQUIRED <= files.keys() or
            any(not RUNTIME.fullmatch(key) for key in files) or
            any(not re.fullmatch('[a-f0-9]{64}', v) for v in files.values())):
        raise ValueError('Invalid 100 m Ladder manifest')
    return rev, files


def download(rev):
    return subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
        '--max-filesize', '60000000', '--max-time', '60',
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
                raise ValueError('Unexpected 100 m Ladder entry: ' + key)
            data[key] = archive.read(entry)
            if sha256(data[key]).hexdigest() != digest:
                raise ValueError('100 m Ladder content mismatch: ' + key)
    if (f'rel="canonical" href="{SITE}"'.encode() not in data['index.html']
            or '#100mのはしご'.encode() not in data['js/share.js']
            or f'name="twitter:image" content="{SITE}assets/home.jpg"'.encode() not in data['index.html']):
        raise ValueError('Unexpected 100 m Ladder URL')
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        path = target / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    print('Staged 100 m Ladder', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: outside.pop(k) for k in list(outside) if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('100 m Ladder inventory or digest mismatch')


def verify_live(fetch=public_file):
    rev, files = manifest()
    pending = ['', *files]
    types = {'.js': (b'application/javascript', b'text/javascript'), '.html': (b'text/html',),
             '.css': (b'text/css',), '.webp': (b'image/webp',), '.svg': (b'image/svg+xml',),
             '.jpg': (b'image/jpeg',), '.png': (b'image/png',)}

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
            print('Verified 100 m Ladder', SITE, rev, len(files), 'files and root')
            return
    raise ValueError('100 m Ladder not current: ' + ', '.join(SITE + k for k in pending))
