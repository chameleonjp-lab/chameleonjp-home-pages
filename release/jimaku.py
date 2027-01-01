"""Publish only the approved live caption runtime at /jimaku_challenge/."""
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

NAME = 'jimaku_challenge'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
MAX_FILE = 3 * 1024 * 1024
DUBS = ('en', 'es', 'pt-BR', 'zh-CN', 'zh-TW', 'fr', 'de', 'it',
        'ko', 'ru', 'id', 'tr', 'vi', 'th')
REQUIRED = {
    'credits.txt', 'broadcast.mjs', 'locale.mjs', 'bulletin.mjs',
    'assets/bulletin.m4a', 'ui/ja.json', 'stories/ja.json',
    *(f'ui/{code}.json' for code in DUBS),
    *(f'stories/{code}.json' for code in DUBS),
    *(f'audio/{code}.bin' for code in DUBS),
    'index.html', 'style.css', 'game.js', 'ad-slot.mjs', 'captions.mjs',
    'cuts.mjs', 'export-panel.mjs', 'export-video.mjs', 'news.mjs',
    'next-video.mjs', 'rounds.mjs', 'score.mjs', 'words.mjs',
    'vendor/mediabunny-1.66.8.mjs', 'vendor/mediabunny-license.txt',
    'assets/poster.jpg', 'assets/intro.m4a',
    *(f'assets/news-{i:02}.mp4' for i in range(1, 24)),
}


def unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError('Repeated entry in jimaku.json')
    return fields


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes(), object_pairs_hook=unique)
    rev, files = pin['commit'], pin['files']
    if (set(pin) != {'commit', 'files'} or not re.fullmatch('[a-f0-9]{40}', rev) or
            files.keys() != REQUIRED or
            any(not re.fullmatch('[a-f0-9]{64}', v) for v in files.values())):
        raise ValueError('Invalid jimaku_challenge release')
    return rev, files


def download(rev):
    return subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
        '--max-filesize', '100663296', '--max-time', '90',
        f'https://codeload.github.com/chameleonjp-lab/{NAME}/zip/{rev}'
    ], timeout=285)


def install(root, fetch=download):
    rev, files = manifest()
    source = f'{NAME}-{rev}/dist/'
    data = {}
    with ZipFile(BytesIO(fetch(rev))) as archive:
        for item in archive.infolist():
            if not item.filename.startswith(source) or item.is_dir():
                continue
            key = item.filename[len(source):]
            if (key not in files or key in data or not 0 < item.file_size <= MAX_FILE or
                    stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError('Unexpected jimaku_challenge entry: ' + key)
            body = archive.read(item)
            if sha256(body).hexdigest() != files[key]:
                raise ValueError('Mismatched jimaku_challenge content: ' + key)
            data[key] = body
    if data.keys() != REQUIRED:
        raise ValueError('Incomplete jimaku_challenge archive')
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        dest = target / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
    print('Staged jimaku_challenge', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: value for k, value in outside.items() if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Unexpected jimaku_challenge inventory')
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
    script = (b'application/javascript', b'text/javascript')
    types = {'.js': script, '.mjs': script,
             '.html': (b'text/html',), '.css': (b'text/css',),
             '.mp4': (b'video/mp4',), '.jpg': (b'image/jpeg',),
             '.m4a': (b'audio/mp4', b'audio/x-m4a', b'video/mp4', b'audio/m4a'),
             '.json': (b'application/json',),
             '.bin': (b'application/octet-stream',),
             '.txt': (b'text/plain',)}
    pending = ['', *files]

    def matches(path):
        key = path or 'index.html'
        try:
            body, mime = fetch(SITE + path)
            return (mime in types[Path(key).suffix] and
                    sha256(body).hexdigest() == files[key])
        except (ValueError, OSError, subprocess.SubprocessError):
            return False

    for delay in (0, 6, 15, 30):
        time.sleep(delay)
        with ThreadPoolExecutor(4) as pool:
            pending = [p for p, ok in zip(pending, pool.map(matches, pending)) if not ok]
        if not pending:
            print('Verified jimaku_challenge', SITE, rev, len(files), 'files and root')
            return
    raise ValueError('jimaku_challenge not current: ' + ', '.join(SITE + p for p in pending))


if __name__ == '__main__':
    verify_live()
