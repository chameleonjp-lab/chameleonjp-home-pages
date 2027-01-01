"""Publish the PDCA game directly under /pdca_cycle/."""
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

NAME = 'pdca_cycle'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
MAX_FILE = 3 * 1024 * 1024
REQUIRED = {
    'css/style.css',
    'data/ending.js',
    'data/hand.js',
    'data/lang.js',
    'data/lines.js',
    'data/modes.js',
    'data/talk-m.js',
    'data/talk-p.js',
    'data/voice.js',
    'data/words.js',
    'data/words/de.js',
    'data/words/es.js',
    'data/words/fr.js',
    'data/words/id.js',
    'data/words/it.js',
    'data/words/ko.js',
    'data/words/pt-BR.js',
    'data/words/ru.js',
    'data/words/th.js',
    'data/words/tr.js',
    'data/words/vi.js',
    'data/words/zh-CN.js',
    'data/words/zh-TW.js',
    'index.html',
    'js/actor.js',
    'js/auto.js',
    'js/comment.js',
    'js/core.js',
    'js/ending.js',
    'js/flat.js',
    'js/gallery.js',
    'js/gif.js',
    'js/gripe.js',
    'js/guide.js',
    'js/i18n.js',
    'js/ideas.js',
    'js/ideas2.js',
    'js/ideas3.js',
    'js/ideas4.js',
    'js/ideas5.js',
    'js/koma.js',
    'js/main.js',
    'js/movie.js',
    'js/story.js',
    'js/tune.js',
    'vendor/THREE-LICENSE.txt',
    'vendor/three.min.js',
}


def unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError('Repeated entry in pdca.json')
    return fields


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes(), object_pairs_hook=unique)
    rev, files = pin['commit'], pin['files']
    if (set(pin) != {'commit', 'files'} or not re.fullmatch('[a-f0-9]{40}', rev) or
            files.keys() != REQUIRED or
            any(not re.fullmatch('[a-f0-9]{64}', v) for v in files.values())):
        raise ValueError('Invalid pdca release')
    return rev, files


def download(rev):
    return subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
        '--max-filesize', '33554432', '--max-time', '60',
        f'https://codeload.github.com/chameleonjp-lab/{NAME}/zip/{rev}'
    ], timeout=200)


def install(root, fetch=download):
    rev, files = manifest()
    source = f'{NAME}-{rev}/'
    data = {}
    with ZipFile(BytesIO(fetch(rev))) as archive:
        for item in archive.infolist():
            if not item.filename.startswith(source) or item.is_dir():
                continue
            key = item.filename[len(source):]
            if key in {'README.md', 'tests/browser.cjs', 'tests/movie.cjs', 'tests/powers.cjs', 'tests/words.cjs',
                       'tests/audio.cjs', 'tests/gameplay.cjs', 'tests/layout.cjs', 'tests/recording.cjs',
                       '.github/workflows/legacy-navigation.yml', 'legacy-entry/index.html'}:
                continue
            if (key not in files or key in data or item.file_size > MAX_FILE or
                    stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError('Unexpected pdca entry: ' + key)
            body = archive.read(item)
            if sha256(body).hexdigest() != files[key]:
                raise ValueError('Mismatched pdca content: ' + key)
            data[key] = body
    if data.keys() != REQUIRED:
        raise ValueError('Incomplete pdca archive')
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        dest = target / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
    print('Staged pdca', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: value for k, value in outside.items() if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Unexpected pdca inventory')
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
             '.html': (b'text/html',), '.css': (b'text/css',), '.txt': (b'text/plain',)}
    # Also verify the exact asset URLs used by the progress screen.
    boot_files = [name for name in files if name.endswith(('.css', '.js')) and not name.startswith('data/words/')]
    pending = ['', *files, *(name + '?v=14' for name in boot_files)]

    def matches(path):
        key = path.partition('?')[0] or 'index.html'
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
            print('Verified pdca', SITE, rev, len(files), 'files and root plus', len(boot_files), 'versioned URLs')
            return
    raise ValueError('pdca not current: ' + ', '.join(SITE + p for p in pending))

