"""Publish only the reviewed runtime at /irregular/."""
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

NAME = 'irregular'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
IMAGE = 'assets/images/share.jpg'
REQUIRED = {'index.html', 'css/style.css', 'src/config.js', 'src/main.js', 'src/ui/share.js',
            'src/core/save.js', 'src/i18n/ja.js', 'assets/models/boss.glb', IMAGE,
            'assets/video/wake.mp4', 'assets/video/wake_tall.mp4', 'vendor/three.module.js',
            'vendor/three-LICENSE.txt', 'vendor/budoux/LICENSE', 'assets/fonts/LICENSE.txt',
            'assets/fonts/LICENSE-VT323.txt'}
PATH = re.compile(r'index\.html|css/style\.css|src/(?:[\w-]+/)?[\w-]+\.js|'
                  r'assets/(?:images/[\w-]+\.jpg|models/\w+\.glb|textures/\w+\.jpg|'
                  r'sounds/[\w-]+\.mp3|fonts/[\w-]+\.(?:woff2|txt)|video/wake(?:_tall)?\.mp4)|'
                  r'vendor/(?:three-LICENSE\.txt|budoux/LICENSE|(?:utils/|budoux/)?[\w.-]+\.js)', re.ASCII)


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes())
    rev, files = pin['commit'], pin['files']
    if (not re.fullmatch('[a-f0-9]{40}', rev) or not REQUIRED <= files.keys()
            or any(not PATH.fullmatch(k) or not re.fullmatch('[a-f0-9]{64}', v)
                   for k, v in files.items())):
        raise ValueError('Invalid Irregular manifest')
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
                raise ValueError('Unexpected Irregular entry: ' + key)
            body = source.read(entry)
            if sha256(body).hexdigest() != files[key]:
                raise ValueError('Irregular content mismatch: ' + key)
            data[key] = body
    if data.keys() != files.keys():
        raise ValueError('Incomplete Irregular package')
    for marker in (f'rel="canonical" href="{SITE}"', f'property="og:url" content="{SITE}"',
                   f'property="og:image" content="{SITE}{IMAGE}"',
                   'name="twitter:card" content="summary_large_image"'):
        if marker.encode() not in data['index.html']:
            raise ValueError('Incorrect Irregular preview: ' + marker)
    if f"export const PAGE = '{SITE}'".encode() not in data['src/config.js']:
        raise ValueError('Incorrect Irregular share link')
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        path = target / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    print('Staged Irregular', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: outside.pop(k) for k in list(outside) if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Irregular inventory or digest mismatch')


def verify_live(fetch=public_file):
    rev, files = manifest()
    pending = [''] + sorted(files)
    audio = {}

    def check(path):
        key = path or 'index.html'
        try:
            body, mime = fetch(SITE + path)
            if sha256(body).hexdigest() != files[key]:
                print('Irregular SHA-256 mismatch:', key)
                return False
            # The game fetches MP3 bytes for decodeAudioData, not an HTML media element.
            if key.endswith('.mp3'):
                audio[key] = mime
            allowed = {'.html': (b'text/html',), '.css': (b'text/css',), '.jpg': (b'image/jpeg',),
                       '.js': (b'text/javascript', b'application/javascript'),
                       '.mp4': (b'video/mp4',), '.mp3': (b'audio/mpeg', b'audio/mp3', b'application/octet-stream')}
            if mime not in allowed.get(Path(key).suffix, (mime,)):
                print('Unexpected Irregular content type:', key, mime)
                return False
            return True
        except (ValueError, OSError, subprocess.SubprocessError):
            return False

    for pause in (0, 6, 15, 30):
        time.sleep(pause)
        with ThreadPoolExecutor(4) as pool:
            pending = [k for k, ok in zip(pending, pool.map(check, pending)) if not ok]
        if not pending:
            print('Verified MP3 bytes:', len(audio), 'files', sorted(set(audio.values())))
            print('Verified Irregular', SITE, rev, 'including the social card', SITE + IMAGE)
            return
    raise ValueError('Irregular not current: ' + ', '.join(SITE + k for k in pending))
