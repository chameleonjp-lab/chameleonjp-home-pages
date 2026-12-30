"""Publish only the approved New Year’s Eve bell runtime at /bonnoumekkyaku_joyanokane/."""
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

NAME = 'bonnoumekkyaku_joyanokane'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
MAX_FILE = 1024 * 1024
REQUIRED = {
    'index.html', 'style.css', 'data/words.js', 'share/joya-bell.jpg',
    'lib/THREE-LICENSE.txt', 'lib/three.core.min.js', 'lib/three.module.min.js',
    'type/NOTICE.txt', 'type/OFL.txt', 'type/joya-brush.woff2',
}
for folder, modules in {
    'effects': 'awakening brush effects ink',
    'game': 'card core finale game honor language motion share starts',
    'lang': 'ja en es pt-BR zh-Hans fr de ko ru it zh-Hant id tr vi th',
    'scene': 'beam bronze cpu forge hands model temple',
    'type': 'outlines peace',
    'sfx': 'audio music',
}.items():
    REQUIRED.update(f'{folder}/{m}.js' for m in modules.split())
REQUIRED.update(f'sfx/{m}.mp3' for m in 'cadence landing stillness stroke0 stroke1 stroke2 temple'.split())
REQUIRED.update(f'sfx/{m}.wav' for m in 'koto matsuri orin perfect taiko'.split())


def unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError('Repeated entry in joya.json')
    return fields


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes(), object_pairs_hook=unique)
    rev, files = pin['commit'], pin['files']
    if (set(pin) != {'commit', 'files'} or not re.fullmatch('[a-f0-9]{40}', rev) or
            files.keys() != REQUIRED or
            any(not re.fullmatch('[a-f0-9]{64}', v) for v in files.values())):
        raise ValueError('Invalid joya release')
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
            # Pages-only marker in the upstream game. Never deploy nested dotfiles.
            if key == '.nojekyll' and not item.file_size and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG):
                continue
            if (key not in files or key in data or item.file_size > MAX_FILE or
                    stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError('Unexpected joya entry: ' + key)
            body = archive.read(item)
            if sha256(body).hexdigest() != files[key]:
                raise ValueError('Mismatched joya content: ' + key)
            data[key] = body
    if data.keys() != REQUIRED:
        raise ValueError('Incomplete joya archive')
    html = data['index.html'].decode()
    if (any(tag not in html for tag in (
            f'rel="canonical" href="{SITE}"', f'property="og:url" content="{SITE}"',
            f'property="og:image" content="{SITE}share/joya-bell.jpg"',
            f'name="twitter:image" content="{SITE}share/joya-bell.jpg"'))
            or SITE.encode() not in data['game/share.js'] or b'previewEnding' in data['game/game.js']):
        raise ValueError('Unexpected Joya share or preview settings')
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        dest = target / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
    print('Staged joya', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: value for k, value in outside.items() if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Unexpected joya inventory')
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
             '.html': (b'text/html',), '.css': (b'text/css',), '.jpg': (b'image/jpeg',)}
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
            print('Verified joya', SITE, rev, len(files), 'files and root')
            return
    raise ValueError('joya not current: ' + ', '.join(SITE + p for p in pending))
