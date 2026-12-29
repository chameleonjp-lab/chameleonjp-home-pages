"""Publish only the approved race runtime at /sruatnec/."""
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

NAME = 'sruatnec'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
MAX_FILE = 10 * 1024 * 1024  # The full centaur is 9,648,612 bytes.
REQUIRED = {
    'index.html', 'css/race.css', 'js/main.js', 'js/starts.js', 'js/menu.js', 'js/navigation.js', 'js/touch.js', 'js/ui.js',
    'assets/images/mark.svg', 'assets/images/olympia.png', 'assets/images/share.jpg',
    'assets/models/race-order.bin', 'assets/models/race-far.bin', 'js/render/pixels.wasm', 'vendor/three/LICENSE',
    'vendor/three/BufferGeometryUtils.js', 'vendor/three/GLTFLoader.js',
    'vendor/three/three.core.min.js', 'vendor/three/three.module.min.js',
}
REQUIRED.add('js/words.js')
REQUIRED.update(f'js/words/{language}.js' for language in (
    'ja en es pt-BR zh-Hans fr de ko ru it zh-Hant id tr vi th').split())
REQUIRED.update(f'assets/models/{model}.glb' for model in ('Ruatnec', 'Horse', 'Human', 'Centaur', 'King', 'Wizard'))
for folder, modules in {
    'race': 'race meet strategy pace diagnostic crossing clearance forehead reactions carrots backstage swipe',
    'actors': 'actor motion celebrate steps lament palace atelier staff',
    'audio': 'sound',
    'story': 'tale pictures puppet figures frieze',
    'mini': 'run picture play',
    'render': 'kernels runner-worker software fast clock ease',
    'world': 'arena obstacles clip circuit carrots life mood scenery sky sparks stands surface',
}.items():
    REQUIRED.update(f'js/{folder}/{m}.js' for m in modules.split())
REQUIRED.update(f'assets/sounds/{sound}.wav' for sound in (
    'step1 step2 step3 step4 land splash swing butt shove fall snort1 snort2 squeal grunt yelp '
    'nicker neigh crunch kick gear clunk magic pant lament sob lyre drum').split())
REQUIRED.update(f'assets/sounds/{sound}.mp3' for sound in (
    'crowd cheer hooray groan laugh huh hush song race victory dirge '
    'king2 king3 king6 promise why home free').split())
REQUIRED.update(f'assets/sounds/tale{page}.mp3' for page in range(1, 12))


def unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError('Repeated entry in sruatnec.json')
    return fields


def manifest():
    pin = json.loads(Path(__file__).with_suffix('.json').read_bytes(), object_pairs_hook=unique)
    rev, files = pin['commit'], pin['files']
    if (set(pin) != {'commit', 'files'} or not re.fullmatch('[a-f0-9]{40}', rev) or
            files.keys() != REQUIRED or
            any(not re.fullmatch('[a-f0-9]{64}', v) for v in files.values())):
        raise ValueError('Invalid sruatnec release')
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
                raise ValueError('Unexpected sruatnec entry: ' + key)
            body = archive.read(item)
            if sha256(body).hexdigest() != files[key]:
                raise ValueError('Mismatched sruatnec content: ' + key)
            data[key] = body
    if data.keys() != REQUIRED:
        raise ValueError('Incomplete sruatnec archive')
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        dest = target / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
    print('Staged sruatnec', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: value for k, value in outside.items() if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Unexpected sruatnec inventory')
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
             '.html': (b'text/html',), '.css': (b'text/css',)}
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
            print('Verified sruatnec', SITE, rev, len(files), 'files and root')
            return
    raise ValueError('sruatnec not current: ' + ', '.join(SITE + p for p in pending))
