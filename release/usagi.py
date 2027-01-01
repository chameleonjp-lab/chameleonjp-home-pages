"""Publish only the reviewed runtime at /usagi_no_hoshihiroi/."""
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

NAME = 'usagi_no_hoshihiroi'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
IMAGE = 'assets/images/share.jpg'
REQUIRED = {'index.html', 'src/main.js', 'src/core/input.js', 'src/core/starts.js', 'src/ui/share.js', 'src/ui/book.js', 'styles/style.css',
            'src/core/save.js', 'src/render/spikes.js', 'src/audio/spiked.js',
            'assets/models/rabbit.bin', 'src/i18n/lang/ja.js', IMAGE,
            'vendor/three/three.module.js', 'vendor/meshopt/meshopt_decoder.mjs'}
PATH = re.compile(r'index\.html|styles/style\.css|src/(?:[\w-]+/){0,2}[\w-]+\.js|'
                  r'assets/(?:images/share\.jpg|models/\w+\.bin|(?:art|wear)/\w+\.webp|fonts/[\w-]+\.woff2)|'
                  r'vendor/(?:three/three\.(?:core|module)\.js|meshopt/meshopt_decoder\.mjs)|'
                  r'licenses/[\w-]+\.txt', re.ASCII)


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes())
    rev, files = pin['commit'], pin['files']
    if (not re.fullmatch('[a-f0-9]{40}', rev) or not REQUIRED <= files.keys()
            or any(not PATH.fullmatch(k) or not re.fullmatch('[a-f0-9]{64}', v)
                   for k, v in files.items())):
        raise ValueError('Invalid Usagi manifest')
    return rev, files


def download(rev):
    return subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
        '--max-filesize', '40000000', '--max-time', '60',
        f'https://codeload.github.com/chameleonjp-lab/{NAME}/zip/{rev}'
    ], timeout=200)


def install(root, fetch=download):
    rev, files = manifest()
    base = f'{NAME}-{rev}/'
    data = {}
    with ZipFile(BytesIO(fetch(rev))) as source:
        for entry in source.infolist():
            if not entry.filename.startswith(base):
                continue
            key = entry.filename[len(base):]
            if key not in files:
                continue
            if (key in data or stat.S_ISLNK(entry.external_attr >> 16)
                    or entry.file_size > 4000000):
                raise ValueError('Unexpected Usagi entry: ' + key)
            body = source.read(entry)
            if sha256(body).hexdigest() != files[key]:
                raise ValueError('Usagi content mismatch: ' + key)
            data[key] = body
    if data.keys() != files.keys():
        raise ValueError('Incomplete Usagi package')
    for marker in (f'rel="canonical" href="{SITE}"', f'property="og:url" content="{SITE}"',
                   f'property="og:image" content="{SITE}{IMAGE}"',
                   f'name="twitter:image" content="{SITE}{IMAGE}"',
                   'name="twitter:card" content="summary_large_image"'):
        if marker.encode() not in data['index.html']:
            raise ValueError('Incorrect Usagi preview: ' + marker)
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        path = target / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    print('Staged Usagi', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: outside.pop(k) for k in list(outside) if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Usagi inventory or digest mismatch')


def verify_live(fetch=public_file):
    rev, files = manifest()
    pending = [''] + sorted(REQUIRED)

    def check(path):
        key = path or 'index.html'
        try:
            body, mime = fetch(SITE + path)
            allowed = {'.html': (b'text/html',), '.css': (b'text/css',), '.jpg': (b'image/jpeg',),
                       '.js': (b'text/javascript', b'application/javascript'),
                       '.mjs': (b'text/javascript', b'application/javascript')}
            return sha256(body).hexdigest() == files[key] and mime in allowed.get(Path(key).suffix, (mime,))
        except (ValueError, OSError, subprocess.SubprocessError):
            return False

    for pause in (0, 6, 15, 30):
        time.sleep(pause)
        with ThreadPoolExecutor(4) as pool:
            pending = [k for k, ok in zip(pending, pool.map(check, pending)) if not ok]
        if not pending:
            print('Verified Usagi', SITE, rev, 'including the social card', SITE + IMAGE)
            return
    raise ValueError('Usagi not current: ' + ', '.join(SITE + k for k in pending))
