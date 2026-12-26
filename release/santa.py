"""Manual, pinned release for 12月26日のサンタ. No project Pages."""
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

# The repository and public folder changed together. The Lab counter did not.
NAME = 'santa_flyingdisc'
GAME_ID = 'santa_-flyingdisc'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
IMAGE = 'assets/images/preview.jpg'
MUSIC = 'assets/audio/snow-swing.mp3'
EFFECTS = {f'assets/audio/{name}.mp3' for name in ('disc', 'glass', 'cat', 'laugh', 'angry')}
REQUIRED = {'index.html', 'css/style.css', MUSIC, *EFFECTS,
            'assets/images/delivery.webp', IMAGE,
            'vendor/three.min.js', 'vendor/three-LICENSE.txt', 'vendor/mochiy.woff', 'vendor/Mochiy-OFL.txt',
            *(f'js/{module}.js' for module in ('assets', 'audio', 'game', 'gift', 'i18n', 'locales', 'physics', 'result', 'santa', 'scene', 'starts'))}
ASSET = re.compile(r'assets/(?:images/\w+\.webp|motions/\w+\.json)', re.ASCII)


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes())
    rev, files = pin['commit'], pin['files']
    if (not re.fullmatch('[a-f0-9]{40}', rev) or not REQUIRED <= files.keys()
            or any((k not in REQUIRED and not ASSET.fullmatch(k)) or not re.fullmatch('[a-f0-9]{64}', v)
                   for k, v in files.items())):
        raise ValueError('Invalid Santa manifest')
    return rev, files


def download(rev):
    return subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
        '--max-filesize', '20000000', '--max-time', '60',
        f'https://codeload.github.com/chameleonjp-lab/{NAME}/zip/{rev}'
    ], timeout=200)


def install(root, fetch=download):
    rev, files = manifest()
    data = {}
    with ZipFile(BytesIO(fetch(rev))) as archive:
        for key, digest in files.items():
            entry = archive.getinfo(f'{NAME}-{rev}/{key}')
            if stat.S_ISLNK(entry.external_attr >> 16) or entry.file_size > 4000000:
                raise ValueError('Unexpected Santa entry: ' + key)
            data[key] = archive.read(entry)
            if sha256(data[key]).hexdigest() != digest:
                raise ValueError('Santa content mismatch: ' + key)
    if (f'rel="canonical" href="{SITE}"'.encode() not in data['index.html']
            or b'js/audio.js' not in data['index.html'] or MUSIC.encode() not in data['js/audio.js']
            or b'id="language"' not in data['index.html']
            or b'js/locales.js' not in data['index.html'] or b'js/i18n.js' not in data['index.html']
            or b'js/result.js' not in data['index.html'] or b'js/starts.js' not in data['index.html']
            or f'name="twitter:image" content="{SITE}assets/images/preview.jpg"'.encode() not in data['index.html']):
        raise ValueError('Unexpected Santa entry point, music or sharing metadata')
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        path = target / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    print('Staged Santa', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: outside.pop(k) for k in list(outside) if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Santa inventory or digest mismatch')


def verify_live(fetch=public_file):
    rev, files = manifest()
    pending = ['', *files]
    types = {'.js': (b'application/javascript', b'text/javascript'), '.html': (b'text/html',),
             '.css': (b'text/css',), '.jpg': (b'image/jpeg',),
             '.mp3': (b'audio/mpeg', b'audio/mp3', b'application/octet-stream')}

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
            print('Verified Santa', SITE, rev, len(files), 'files and root')
            return
    raise ValueError('Santa not current: ' + ', '.join(SITE + k for k in pending))
